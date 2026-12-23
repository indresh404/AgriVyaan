import 'dart:io';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_pdf_text/flutter_pdf_text.dart';

import '../models/soil_health_card.dart';
import 'api_service.dart';

/// Complete structured extraction result from a Soil Health Card photo or PDF.
class SoilCardExtractionResult {
  final Map<String, double?> nutrients;
  final Map<String, NutrientStatus> nutrientStatuses;
  final String? cardNumber;
  final String? sampleId;
  final String? farmerName;
  final String? fatherHusbandName;
  final String? village;
  final String? tehsil;
  final String? district;
  final String? state;
  final String? totalLandHolding;
  final DateTime? sampleDate;
  final String? soilType;
  final String? soilColour;
  final String? soilTexture;
  final String? location;
  final List<String> fertilizerRecommendations;
  final List<String> nutrientRecommendations;
  final List<String> cropRecommendations;
  final String? rawText;

  const SoilCardExtractionResult({
    this.nutrients = const {},
    this.nutrientStatuses = const {},
    this.cardNumber,
    this.sampleId,
    this.farmerName,
    this.fatherHusbandName,
    this.village,
    this.tehsil,
    this.district,
    this.state,
    this.totalLandHolding,
    this.sampleDate,
    this.soilType,
    this.soilColour,
    this.soilTexture,
    this.location,
    this.fertilizerRecommendations = const [],
    this.nutrientRecommendations = const [],
    this.cropRecommendations = const [],
    this.rawText,
  });

  bool get hasAnyData =>
      nutrients.values.any((v) => v != null) ||
      (cardNumber?.isNotEmpty ?? false) ||
      (sampleId?.isNotEmpty ?? false) ||
      (farmerName?.isNotEmpty ?? false) ||
      (village?.isNotEmpty ?? false) ||
      (district?.isNotEmpty ?? false) ||
      (soilType?.isNotEmpty ?? false) ||
      fertilizerRecommendations.isNotEmpty ||
      nutrientRecommendations.isNotEmpty ||
      cropRecommendations.isNotEmpty;

  SoilCardExtractionResult mergeWith(SoilCardExtractionResult fallback) {
    final mergedNutrients = <String, double?>{...fallback.nutrients};
    for (final entry in nutrients.entries) {
      if (entry.value != null) mergedNutrients[entry.key] = entry.value;
    }
    final mergedStatuses = <String, NutrientStatus>{
      ...fallback.nutrientStatuses,
      ...nutrientStatuses,
    };
    return SoilCardExtractionResult(
      nutrients: mergedNutrients,
      nutrientStatuses: mergedStatuses,
      cardNumber: _pick(cardNumber, fallback.cardNumber),
      sampleId: _pick(sampleId, fallback.sampleId),
      farmerName: _pick(farmerName, fallback.farmerName),
      fatherHusbandName: _pick(fatherHusbandName, fallback.fatherHusbandName),
      village: _pick(village, fallback.village),
      tehsil: _pick(tehsil, fallback.tehsil),
      district: _pick(district, fallback.district),
      state: _pick(state, fallback.state),
      totalLandHolding: _pick(totalLandHolding, fallback.totalLandHolding),
      sampleDate: sampleDate ?? fallback.sampleDate,
      soilType: _pick(soilType, fallback.soilType),
      soilColour: _pick(soilColour, fallback.soilColour),
      soilTexture: _pick(soilTexture, fallback.soilTexture),
      location: _pick(location, fallback.location),
      fertilizerRecommendations: fertilizerRecommendations.isNotEmpty
          ? fertilizerRecommendations
          : fallback.fertilizerRecommendations,
      nutrientRecommendations: nutrientRecommendations.isNotEmpty
          ? nutrientRecommendations
          : fallback.nutrientRecommendations,
      cropRecommendations: cropRecommendations.isNotEmpty
          ? cropRecommendations
          : fallback.cropRecommendations,
      rawText: _pick(rawText, fallback.rawText),
    );
  }

  static String? _pick(String? primary, String? secondary) {
    if (primary != null && primary.trim().isNotEmpty) return primary.trim();
    if (secondary != null && secondary.trim().isNotEmpty) {
      return secondary.trim();
    }
    return null;
  }
}

/// Extracts all Soil Health Card details from photos and PDFs.
/// Prefers backend OCR (Gemini/Sarvam via AgriVyaan backend) and falls back to
/// local PDF text + Android ML Kit OCR.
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
    final result = await extractAll(
      filePath,
      isPdf: isPdf,
      fieldIdForBackend: fieldIdForBackend,
    );
    return result.nutrients;
  }

  Future<SoilCardExtractionResult> extractAll(
    String filePath, {
    required bool isPdf,
    int? fieldIdForBackend,
  }) async {
    lastDraftSoilId = null;
    SoilCardExtractionResult? backendResult;

    // 1) Try backend OCR first (saves draft in DB when fieldId is provided)
    if (fieldIdForBackend != null) {
      try {
        final res = await ApiService.uploadSoilOcr(
          fieldid: fieldIdForBackend,
          file: File(filePath),
        );
        final draftId = (res['soil_id'] ?? '').toString();
        if (draftId.isNotEmpty) lastDraftSoilId = draftId;
        final mapped = _fromBackend(res);
        final rawText = (res['raw_text'] ?? '').toString().trim();
        if (rawText.isNotEmpty) {
          backendResult = mapped.mergeWith(_fromText(rawText));
        } else {
          backendResult = mapped;
        }
        if (backendResult.hasAnyData &&
            backendResult.nutrients.values.where((v) => v != null).length >= 3) {
          return backendResult;
        }
      } catch (e) {
        debugPrint('Backend OCR failed, falling back to local: $e');
      }
    }

    // 2) Local extraction (selectable PDF text + Android ML Kit OCR for scanned PDFs/photos)
    String text = '';
    if (isPdf) {
      try {
        text = await _extractSelectableText(filePath);
      } catch (e) {
        debugPrint('Selectable PDF text extraction failed: $e');
      }
      if (text.trim().length < 25 && Platform.isAndroid) {
        try {
          final ocrText = await _androidPdfChannel.invokeMethod<String>(
                'extractPdfText',
                {'filePath': filePath},
              ) ??
              '';
          if (ocrText.trim().length > text.trim().length) {
            text = ocrText;
          }
        } catch (e) {
          debugPrint('Android PDF OCR failed: $e');
        }
      }
    } else if (Platform.isAndroid) {
      text = await _androidPdfChannel.invokeMethod<String>(
            'extractImageText',
            {'filePath': filePath},
          ) ??
          '';
    } else if (backendResult == null) {
      throw UnsupportedError(
        'Image OCR is currently available on Android or when connected to the backend. Please upload a PDF on this device.',
      );
    }

    if (text.trim().isEmpty) {
      if (backendResult != null && backendResult.hasAnyData) {
        return backendResult;
      }
      throw const FormatException(
        'No text was detected. Make sure the image or PDF is clear and the full card is visible.',
      );
    }

    final localResult = _fromText(text);
    return backendResult != null
        ? backendResult.mergeWith(localResult)
        : localResult;
  }

  SoilCardExtractionResult _fromBackend(Map<String, dynamic> res) {
    final details = res['extracted_details'] is Map
        ? Map<String, dynamic>.from(res['extracted_details'] as Map)
        : <String, dynamic>{};

    dynamic pickVal(String key) => details[key] ?? res[key];
    double? d(String key) {
      final v = pickVal(key);
      if (v is num) return v.toDouble();
      if (v == null) return null;
      return double.tryParse(v.toString().replaceAll(',', '.'));
    }

    String? s(String key) {
      final v = pickVal(key);
      if (v == null) return null;
      final str = v.toString().trim();
      return str.isEmpty || str == 'null' ? null : str;
    }

    List<String> list(String key) {
      final v = pickVal(key);
      if (v is List) {
        return v
            .map((e) => e.toString().trim())
            .where((e) => e.isNotEmpty)
            .toList();
      }
      return const [];
    }

    final nutrients = <String, double?>{
      'pH': d('ph'),
      'EC': d('ec'),
      'Organic Carbon': d('organic_carbon'),
      'Nitrogen (N)': d('nitrogen'),
      'Phosphorus (P)': d('phosphorus'),
      'Potassium (K)': d('potassium'),
      'Sulphur (S)': d('sulphur'),
      'Zinc (Zn)': d('zinc'),
      'Iron (Fe)': d('iron'),
      'Copper (Cu)': d('copper'),
      'Magnesium (Mg)': d('magnesium'),
      'Boron (B)': d('boron'),
    };

    final rawStatuses = pickVal('nutrient_statuses');
    final statuses = <String, NutrientStatus>{};
    const backendKeyToNutrient = {
      'ph': 'pH',
      'ec': 'EC',
      'organic_carbon': 'Organic Carbon',
      'nitrogen': 'Nitrogen (N)',
      'phosphorus': 'Phosphorus (P)',
      'potassium': 'Potassium (K)',
      'sulphur': 'Sulphur (S)',
      'magnesium': 'Magnesium (Mg)',
      'zinc': 'Zinc (Zn)',
      'iron': 'Iron (Fe)',
      'copper': 'Copper (Cu)',
      'boron': 'Boron (B)',
    };
    if (rawStatuses is Map) {
      for (final entry in rawStatuses.entries) {
        final name = backendKeyToNutrient[entry.key.toString()];
        if (name != null && entry.value != null) {
          statuses[name] = _parseStatusWord(entry.value.toString());
        }
      }
    }
    for (final entry in nutrients.entries) {
      if (entry.value != null && !statuses.containsKey(entry.key)) {
        statuses[entry.key] = _inferStatus(entry.key, entry.value!);
      }
    }

    return SoilCardExtractionResult(
      nutrients: nutrients,
      nutrientStatuses: statuses,
      cardNumber: s('card_number'),
      sampleId: s('sample_id'),
      farmerName: s('farmer_name'),
      fatherHusbandName: s('father_husband_name'),
      village: s('village'),
      tehsil: s('tehsil'),
      district: s('district'),
      state: s('state'),
      totalLandHolding: s('total_land_holding'),
      sampleDate: _parseDate(s('sample_date')),
      soilType: s('soil_type'),
      soilColour: s('soil_colour'),
      soilTexture: s('soil_texture'),
      location: s('location'),
      fertilizerRecommendations: list('fertilizer_recommendations'),
      nutrientRecommendations: list('nutrient_recommendations'),
      cropRecommendations: list('crop_recommendations'),
      rawText: s('raw_text'),
    );
  }

  SoilCardExtractionResult _fromText(String text) {
    final nutrients = <String, double?>{
      'pH': _valueAfter(text, [r'p\s*H']),
      'EC': _valueAfter(text, [r'electrical\s+conductivity', r'EC']),
      'Organic Carbon': _valueAfter(text, [r'organic\s+carbon', r'OC']),
      'Nitrogen (N)': _valueAfter(text, [r'available\s+nitrogen', r'nitrogen']),
      'Phosphorus (P)': _valueAfter(text, [r'available\s+phosphorus', r'phosphorus']),
      'Potassium (K)': _valueAfter(text, [r'available\s+potassium', r'potassium']),
      'Sulphur (S)': _valueAfter(text, [r'available\s+sulphur', r'sulphur', r'sulfur']),
      'Zinc (Zn)': _valueAfter(text, [r'available\s+zinc', r'zinc']),
      'Iron (Fe)': _valueAfter(text, [r'available\s+iron', r'iron']),
      'Copper (Cu)': _valueAfter(text, [r'available\s+copper', r'copper']),
      'Magnesium (Mg)': _valueAfter(text, [r'magnesium']),
      'Boron (B)': _valueAfter(text, [r'available\s+boron', r'boron']),
    };

    final statuses = <String, NutrientStatus>{};
    for (final entry in nutrients.entries) {
      if (entry.value != null) {
        statuses[entry.key] = _inferStatus(entry.key, entry.value!);
      }
    }

    final fertilizerRecs = _extractSectionLines(text, [
      r'fertilizer\s+recommendations?',
      r'general\s+recommendations?',
      r'fertilizer\s+dosage',
    ]);
    final nutrientRecs = _extractSectionLines(text, [
      r'nutrient\s+recommendations?',
      r'secondary\s*(?:&|and)?\s*micronutrient\s+recommendations?',
    ]);
    final cropRecs = _extractSectionLines(text, [
      r'crop\s+recommendations?',
      r'recommended\s+crops?',
      r'suitable\s+crops?',
    ]);

    return SoilCardExtractionResult(
      nutrients: nutrients,
      nutrientStatuses: statuses,
      cardNumber: _textAfter(text, [
        r'soil\s+health\s+card\s*(?:no\.?|number)',
        r'card\s*(?:no\.?|number)',
        r'shc\s*(?:no\.?|id)',
      ]),
      sampleId: _textAfter(text, [
        r'sample\s*(?:no\.?|number|id)',
      ]),
      farmerName: _textAfter(text, [
        r"farmer(?:'s)?\s*name",
        r'name\s+of\s+farmer',
      ]),
      fatherHusbandName: _textAfter(text, [
        r"(?:father|husband|father\s*/\s*husband)(?:'s)?\s*name",
      ]),
      village: _textAfter(text, [r'village']),
      tehsil: _textAfter(text, [r'tehsil', r'taluka', r'mandal', r'block']),
      district: _textAfter(text, [r'district']),
      state: _textAfter(text, [r'state']),
      totalLandHolding: _textAfter(text, [
        r'total\s+land\s+holding',
        r'land\s+holding',
      ]),
      sampleDate: _parseDate(
        _textAfter(text, [
          r'sample\s+(?:collection\s+)?date',
          r'date\s+of\s+sample',
          r'testing\s+date',
        ]),
      ),
      soilType: _textAfter(text, [r'soil\s+type']),
      soilColour: _textAfter(text, [r'soil\s+colo(?:u)?r']),
      soilTexture: _textAfter(text, [r'soil\s+texture']),
      location: _textAfter(text, [r'survey\s*(?:no\.?|number)', r'location']),
      fertilizerRecommendations: fertilizerRecs,
      nutrientRecommendations: nutrientRecs,
      cropRecommendations: cropRecs,
      rawText: text,
    );
  }

  Future<String> _extractSelectableText(String filePath) async {
    final document = await PDFDoc.fromPath(filePath);
    return document.text;
  }

  double? _valueAfter(String text, List<String> labels) {
    const unitPart = r'(?:\([^)]*\)|dS/m|kg/ha|mg/kg|ppm|%)?';
    for (final label in labels) {
      final pattern = RegExp(
        '\\b$label\\b\\s*$unitPart\\s*[:=\\-]?\\s*(?:<|>)?\\s*(-?\\d+(?:[.,]\\d+)?)',
        caseSensitive: false,
      );
      final match = pattern.firstMatch(text);
      if (match == null) continue;
      final value = double.tryParse(match.group(1)!.replaceAll(',', '.'));
      if (value != null) return value;
    }
    return null;
  }

  String? _textAfter(String text, List<String> labels) {
    for (final label in labels) {
      final pattern = RegExp(
        '\\b$label\\b\\s*[:=\\-]+\\s*([^\\n\\r]{2,65})',
        caseSensitive: false,
      );
      final match = pattern.firstMatch(text);
      if (match == null) continue;
      final raw = match.group(1)?.trim() ?? '';
      if (raw.isNotEmpty) return raw;
    }
    return null;
  }

  List<String> _extractSectionLines(String text, List<String> headers) {
    final lines = text.split(RegExp(r'\r?\n'));
    final out = <String>[];
    var collecting = false;
    final headerRegex = RegExp(headers.join('|'), caseSensitive: false);
    for (final rawLine in lines) {
      final line = rawLine.trim();
      if (line.isEmpty) {
        if (collecting && out.isNotEmpty) break;
        continue;
      }
      if (!collecting) {
        if (headerRegex.hasMatch(line)) {
          collecting = true;
          final afterColon = line.split(':').skip(1).join(':').trim();
          if (afterColon.isNotEmpty) out.add(afterColon);
        }
      } else {
        if (RegExp(r'^[A-Za-z\s/]{3,35}:\s*$').hasMatch(line)) break;
        out.add(line.replaceFirst(RegExp(r'^[\-\*\u2022\d\.\)]+\s*'), ''));
        if (out.length >= 6) break;
      }
    }
    return out.where((e) => e.trim().isNotEmpty).toList();
  }

  DateTime? _parseDate(String? raw) {
    if (raw == null || raw.trim().isEmpty) return null;
    final iso = DateTime.tryParse(raw.trim());
    if (iso != null) return iso;
    final m = RegExp(r'(\d{1,2})[/\-](\d{1,2})[/\-](\d{2,4})').firstMatch(raw);
    if (m == null) return null;
    final d = int.tryParse(m.group(1)!);
    final mo = int.tryParse(m.group(2)!);
    var y = int.tryParse(m.group(3)!);
    if (d == null || mo == null || y == null) return null;
    if (y < 100) y += 2000;
    if (mo < 1 || mo > 12 || d < 1 || d > 31) return null;
    return DateTime(y, mo, d);
  }

  NutrientStatus _parseStatusWord(String raw) {
    final s = raw.trim().toLowerCase();
    if (s.contains('deficien')) return NutrientStatus.deficient;
    if (s.contains('sufficien')) return NutrientStatus.sufficient;
    if (s.contains('low')) return NutrientStatus.low;
    if (s.contains('medium') || s.contains('moderate')) {
      return NutrientStatus.medium;
    }
    if (s.contains('high')) return NutrientStatus.high;
    return NutrientStatus.normal;
  }

  NutrientStatus _inferStatus(String name, double value) {
    switch (name) {
      case 'pH':
        if (value < 6.0) return NutrientStatus.low;
        if (value > 8.5) return NutrientStatus.high;
        return NutrientStatus.normal;
      case 'EC':
        return value > 1.0 ? NutrientStatus.high : NutrientStatus.normal;
      case 'Organic Carbon':
        if (value < 0.5) return NutrientStatus.low;
        if (value > 0.75) return NutrientStatus.high;
        return NutrientStatus.medium;
      case 'Nitrogen (N)':
        if (value < 280) return NutrientStatus.low;
        if (value > 560) return NutrientStatus.high;
        return NutrientStatus.medium;
      case 'Phosphorus (P)':
        if (value < 10) return NutrientStatus.low;
        if (value > 25) return NutrientStatus.high;
        return NutrientStatus.medium;
      case 'Potassium (K)':
        if (value < 108) return NutrientStatus.low;
        if (value > 280) return NutrientStatus.high;
        return NutrientStatus.medium;
      case 'Sulphur (S)':
        return value < 10 ? NutrientStatus.deficient : NutrientStatus.sufficient;
      case 'Zinc (Zn)':
        return value < 0.6 ? NutrientStatus.deficient : NutrientStatus.sufficient;
      case 'Iron (Fe)':
        return value < 4.5 ? NutrientStatus.deficient : NutrientStatus.sufficient;
      case 'Copper (Cu)':
        return value < 0.2 ? NutrientStatus.deficient : NutrientStatus.sufficient;
      case 'Magnesium (Mg)':
        return value < 1.0 ? NutrientStatus.deficient : NutrientStatus.sufficient;
      case 'Boron (B)':
        return value < 0.5 ? NutrientStatus.deficient : NutrientStatus.sufficient;
      default:
        return NutrientStatus.normal;
    }
  }
}
