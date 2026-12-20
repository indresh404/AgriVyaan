import 'dart:io';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_pdf_text/flutter_pdf_text.dart';

import 'api_service.dart';

/// Extracts soil measurements from Soil Health Card PDFs and images.
/// Prefers backend OCR (Sarvam via AgriVyaan backend) and falls back to local extraction.
class SoilHealthCardExtractionService {
  static const MethodChannel _androidPdfChannel =
      MethodChannel('com.example.app/downloads');

  /// Backend `soil_id` of the unverified draft created by `/soil/ocr` for the
  /// most recent upload, if any. Used so review updates the draft instead of
  /// inserting a duplicate row.
  String? lastDraftSoilId;

  Future<Map<String, double?>> extractValues(
    String filePath, {
    required bool isPdf,
    int? fieldIdForBackend,
  }) async {
    lastDraftSoilId = null;
    // 1) Try backend OCR first (saves draft in DB when fieldId is provided)
    if (fieldIdForBackend != null) {
      try {
        final res = await ApiService.uploadSoilOcr(fieldid: fieldIdForBackend, file: File(filePath));
        final draftId = (res['soil_id'] ?? '').toString();
        if (draftId.isNotEmpty) lastDraftSoilId = draftId;
        final mapped = _fromBackend(res);
        if (mapped.values.any((v) => v != null)) {
          return mapped;
        }
        // if backend returned no values but succeeded, keep going to local parse as fallback
        if (res['raw_text'] != null && res['raw_text'].toString().trim().isNotEmpty) {
          return _fromText(res['raw_text'].toString());
        }
      } catch (e) {
        debugPrint('Backend OCR failed, falling back to local: $e');
      }
    }

    // 2) Local fallback (existing behavior)
    final String text;
    if (Platform.isAndroid) {
      text = await _androidPdfChannel.invokeMethod<String>(
            isPdf ? 'extractPdfText' : 'extractImageText',
            {'filePath': filePath},
          ) ??
          '';
    } else if (isPdf) {
      text = await _extractSelectableText(filePath);
    } else {
      throw UnsupportedError(
        'Image OCR is currently available on Android. Please upload a PDF on this device.',
      );
    }
    if (text.trim().isEmpty) {
      throw const FormatException(
        'No text was detected. Make sure the image is clear and the full card is visible.',
      );
    }

    return _fromText(text);
  }

  Map<String, double?> _fromBackend(Map<String, dynamic> res) {
    double? d(dynamic v) => (v is num) ? v.toDouble() : double.tryParse('$v');
    return {
      'pH': d(res['ph']),
      'EC': d(res['ec']),
      'Organic Carbon': d(res['organic_carbon']),
      'Nitrogen (N)': d(res['nitrogen']),
      'Phosphorus (P)': d(res['phosphorus']),
      'Potassium (K)': d(res['potassium']),
      'Sulphur (S)': d(res['sulphur']),
      'Zinc (Zn)': d(res['zinc']),
      'Iron (Fe)': d(res['iron']),
      'Copper (Cu)': d(res['copper']),
      'Magnesium (Mg)': d(res['magnesium']),
      'Boron (B)': d(res['boron']),
    };
  }

  Map<String, double?> _fromText(String text) {
    return {
      'pH': _valueAfter(text, [r'p\s*H']),
      'EC': _valueAfter(text, [r'EC', r'electrical\s+conductivity']),
      'Organic Carbon': _valueAfter(text, [r'organic\s+carbon']),
      'Nitrogen (N)': _valueAfter(text, [r'available\s+nitrogen', r'nitrogen']),
      'Phosphorus (P)': _valueAfter(text, [r'available\s+phosphorus', r'phosphorus']),
      'Potassium (K)': _valueAfter(text, [r'available\s+potassium', r'potassium']),
      'Sulphur (S)': _valueAfter(text, [r'sulphur', r'sulfur']),
      'Zinc (Zn)': _valueAfter(text, [r'zinc']),
      'Iron (Fe)': _valueAfter(text, [r'iron']),
      'Copper (Cu)': _valueAfter(text, [r'copper']),
      'Magnesium (Mg)': _valueAfter(text, [r'magnesium']),
      'Boron (B)': _valueAfter(text, [r'boron']),
    };
  }

  Future<String> _extractSelectableText(String filePath) async {
    final document = await PDFDoc.fromPath(filePath);
    return document.text;
  }

  double? _valueAfter(String text, List<String> labels) {
    for (final label in labels) {
      final pattern = RegExp(
        '\\b$label\\b\\s*(?:\\([^)]*\\))?\\s*[:=\\-]?\\s*(?:<|>)?\\s*(-?\\d+(?:[.,]\\d+)?)',
        caseSensitive: false,
      );
      final match = pattern.firstMatch(text);
      if (match == null) continue;
      final value = double.tryParse(match.group(1)!.replaceAll(',', '.'));
      if (value != null) return value;
    }
    return null;
  }
}
