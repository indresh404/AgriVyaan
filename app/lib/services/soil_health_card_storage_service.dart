import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../models/soil_health_card.dart';

/// Service for managing Soil Health Card records with Supabase database & storage
/// and local storage fallback.
class SoilHealthCardStorageService {
  static const String _storageKey = 'agrivyaan_soil_health_cards';

  SupabaseClient get _supabase => Supabase.instance.client;

  /// Loads all saved Soil Health Cards from Supabase (or local storage fallback).
  /// Returns a map of fieldId -> list of SoilHealthCard records.
  Future<Map<String, List<SoilHealthCard>>> loadCards({String? fid}) async {
    final currentFid = fid ?? _supabase.auth.currentUser?.id;

    if (currentFid != null && currentFid.isNotEmpty) {
      try {
        final ownFields = await _supabase
            .from('fields')
            .select('fieldid')
            .eq('fid', currentFid);
        final fieldIds = (ownFields as List<dynamic>)
            .map((field) => field['fieldid'].toString())
            .toList();
        if (fieldIds.isEmpty) return {};
        final response = await _supabase
            .from('soil_health')
            .select()
            .inFilter('fieldid', fieldIds)
            .order('upload_date', ascending: false);

        final List<dynamic> data = response as List<dynamic>;
        final Map<String, List<SoilHealthCard>> result = {};

        for (final item in data) {
          final card = _soilHealthCardFromMap(item as Map<String, dynamic>);
          final fieldId = card.fieldId;
          if (!result.containsKey(fieldId)) {
            result[fieldId] = [];
          }
          result[fieldId]!.add(card);
        }

        // Cache locally
        await saveCards(result);
        return result;
      } catch (e) {
        debugPrint('Error fetching soil health cards from Supabase: $e');
      }
    }

    // Fallback to local storage
    return await _loadLocalCards();
  }

  /// Uploads a report file to the private Supabase Storage bucket.
  Future<String> uploadReportFile(String filePath, String fieldId) async {
    final file = File(filePath);
    if (!await file.exists()) {
      throw FileSystemException(
        'Selected soil report file no longer exists.',
        filePath,
      );
    }

    final fileName =
        '${DateTime.now().millisecondsSinceEpoch}_${filePath.split(Platform.pathSeparator).last}';
    final storagePath = '$fieldId/$fileName';
    try {
      await _supabase.storage.from('soil-reports').upload(storagePath, file);
      return storagePath;
    } catch (e) {
      debugPrint('Error uploading soil report file to Supabase Storage: $e');
      rethrow;
    }
  }

  /// Adds a single card for a field and persists to Supabase & local cache.
  Future<void> addCard(
    Map<String, List<SoilHealthCard>> allCards,
    String fieldId,
    SoilHealthCard card, {
    String? localFilePath,
    String? fid,
    bool localOnly = false,
  }) async {
    if (localOnly) {
      _cacheNewCard(allCards, fieldId, card);
      await saveCards(allCards);
      return;
    }
    if (fid == null || fid.isEmpty) {
      throw StateError(
        'A Supabase farmer profile is required to save this soil report.',
      );
    }

    final storagePath = localFilePath != null && localFilePath.isNotEmpty
        ? await uploadReportFile(localFilePath, fieldId)
        : null;

    String? previousCurrentId;
    for (final existing in allCards[fieldId] ?? <SoilHealthCard>[]) {
      if (existing.isCurrent) {
        previousCurrentId = existing.id;
        break;
      }
    }

    await _supabase
        .from('soil_health')
        .update({'is_current': false})
        .eq('fid', fid)
        .eq('fieldid', fieldId)
        .eq('is_current', true);

    final currentCard = card.copyWith(isCurrent: true);
    try {
      final inserted = await _supabase
          .from('soil_health')
          .insert(
            _soilHealthCardToMap(
              currentCard,
              fid: fid,
              sourceFileUrl: storagePath,
            ),
          )
          .select('shid')
          .single();
      final savedCard = currentCard.copyWith(id: inserted['shid'].toString());
      _cacheNewCard(allCards, fieldId, savedCard);
      await saveCards(allCards);
    } catch (e) {
      if (previousCurrentId != null) {
        await _supabase
            .from('soil_health')
            .update({'is_current': true})
            .eq('shid', previousCurrentId)
            .eq('fid', fid);
      }
      rethrow;
    }
  }

  void _cacheNewCard(
    Map<String, List<SoilHealthCard>> allCards,
    String fieldId,
    SoilHealthCard card,
  ) {
    final fieldCards = allCards[fieldId] ?? [];
    final updatedCards = fieldCards.map((c) {
      if (c.isCurrent) {
        return c.copyWith(isCurrent: false);
      }
      return c;
    }).toList();

    updatedCards.insert(0, card.copyWith(isCurrent: true));
    allCards[fieldId] = updatedCards;
  }

  /// Saves the full map of Soil Health Cards to SharedPreferences local storage.
  Future<void> saveCards(Map<String, List<SoilHealthCard>> cards) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final Map<String, dynamic> jsonMap = {};
      for (final entry in cards.entries) {
        jsonMap[entry.key] = entry.value.map((c) => c.toJson()).toList();
      }
      await prefs.setString(_storageKey, jsonEncode(jsonMap));
    } catch (_) {}
  }

  /// Gets cards for a specific field.
  List<SoilHealthCard> getCardsForField(
    Map<String, List<SoilHealthCard>> allCards,
    String fieldId,
  ) {
    return allCards[fieldId] ?? [];
  }

  /// Gets the current card for a specific field.
  SoilHealthCard? getCurrentCardForField(
    Map<String, List<SoilHealthCard>> allCards,
    String fieldId,
  ) {
    final fieldCards = allCards[fieldId] ?? [];
    try {
      return fieldCards.firstWhere((c) => c.isCurrent);
    } catch (_) {
      return fieldCards.isNotEmpty ? fieldCards.first : null;
    }
  }

  /// Updates a specific card and persists.
  Future<void> updateCard(
    Map<String, List<SoilHealthCard>> allCards,
    String fieldId,
    SoilHealthCard updatedCard, {
    String? fid,
    bool localOnly = false,
  }) async {
    final fieldCards = allCards[fieldId] ?? [];
    final index = fieldCards.indexWhere((c) => c.id == updatedCard.id);
    if (index != -1) {
      if (!localOnly) {
        if (fid == null || fid.isEmpty) {
          throw StateError(
            'A Supabase farmer profile is required to update this soil report.',
          );
        }
        final mapData = _soilHealthCardToMap(updatedCard, fid: fid)
          ..remove('source_file_url');
        await _supabase
            .from('soil_health')
            .update(mapData)
            .eq('shid', updatedCard.id)
            .eq('fid', fid);
      }

      fieldCards[index] = updatedCard;
      allCards[fieldId] = fieldCards;
      await saveCards(allCards);
    }
  }

  /// Clears all saved Soil Health Card data.
  Future<void> clearAll() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_storageKey);
  }

  // --- Map Conversions ---
  static SoilHealthCard _soilHealthCardFromMap(Map<String, dynamic> json) {
    final idStr = (json['shid'] ?? json['SHID'] ?? json['id'] ?? '').toString();
    final fieldIdStr =
        (json['fieldid'] ??
                json['FIELDID'] ??
                json['field_id'] ??
                json['fieldId'] ??
                '')
            .toString();

    double? numericValue(Object? value) {
      if (value is num) return value.toDouble();
      if (value is String) return double.tryParse(value);
      return null;
    }

    const nutrientColumns =
        <(String, String, String, String, NutrientCategory)>[
          ('ph', 'pH', '', 'normal', NutrientCategory.soilProperty),
          ('ec', 'EC', 'dS/m', 'normal', NutrientCategory.soilProperty),
          (
            'organic_carbon',
            'Organic Carbon',
            '%',
            'medium',
            NutrientCategory.soilProperty,
          ),
          (
            'nitrogen',
            'Nitrogen (N)',
            'kg/ha',
            'medium',
            NutrientCategory.macronutrient,
          ),
          (
            'phosphorus',
            'Phosphorus (P)',
            'kg/ha',
            'normal',
            NutrientCategory.macronutrient,
          ),
          (
            'potassium',
            'Potassium (K)',
            'kg/ha',
            'normal',
            NutrientCategory.macronutrient,
          ),
          (
            'sulphur',
            'Sulphur (S)',
            'mg/kg',
            'normal',
            NutrientCategory.secondaryNutrient,
          ),
          (
            'magnesium',
            'Magnesium (Mg)',
            'mg/kg',
            'normal',
            NutrientCategory.secondaryNutrient,
          ),
          (
            'zinc',
            'Zinc (Zn)',
            'mg/kg',
            'normal',
            NutrientCategory.micronutrient,
          ),
          (
            'iron',
            'Iron (Fe)',
            'mg/kg',
            'normal',
            NutrientCategory.micronutrient,
          ),
          (
            'copper',
            'Copper (Cu)',
            'mg/kg',
            'normal',
            NutrientCategory.micronutrient,
          ),
          (
            'boron',
            'Boron (B)',
            'mg/kg',
            'normal',
            NutrientCategory.micronutrient,
          ),
        ];
    final nutrients = <SoilNutrientReading>[];
    final storedNutrients = json['nutrients_json'];
    if (storedNutrients is List) {
      for (final item in storedNutrients) {
        if (item is Map) {
          nutrients.add(
            SoilNutrientReading.fromJson(Map<String, dynamic>.from(item)),
          );
        }
      }
    }
    if (nutrients.isEmpty) {
      for (final definition in nutrientColumns) {
        final (column, name, unit, status, category) = definition;
        final value = numericValue(json[column]);
        if (value == null) continue;
        nutrients.add(
          SoilNutrientReading(
            name: name,
            value: value,
            unit: unit,
            status: NutrientStatus.fromJson(status),
            category: category,
          ),
        );
      }
    }

    return SoilHealthCard(
      id: idStr.isNotEmpty
          ? idStr
          : 'shc_${DateTime.now().millisecondsSinceEpoch}',
      fieldId: fieldIdStr,
      cardNumber: json['card_number'] as String?,
      sampleId: json['sample_id'] as String?,
      farmerName: json['farmer_name'] as String?,
      fatherHusbandName: json['father_husband_name'] as String?,
      village: json['village'] as String?,
      tehsil: json['tehsil'] as String?,
      district: json['district'] as String?,
      state: json['state'] as String?,
      totalLandHolding: json['total_land_holding'] as String?,
      registrationDate: json['registration_date'] == null
          ? null
          : DateTime.tryParse(json['registration_date'].toString()),
      sampleDate: json['sample_date'] == null
          ? null
          : DateTime.tryParse(json['sample_date'].toString()),
      uploadDate: json['upload_date'] != null
          ? DateTime.tryParse(json['upload_date'].toString()) ?? DateTime.now()
          : DateTime.now(),
      soilType: json['soil_type'] as String?,
      soilColour: json['soil_colour'] as String?,
      soilTexture: json['soil_texture'] as String?,
      location: json['location'] as String?,
      nutrients: nutrients,
      fertilizerRecommendations: List<String>.from(
        json['fertilizer_recommendations'] as List? ?? [],
      ),
      nutrientRecommendations: List<String>.from(
        json['nutrient_recommendations'] as List? ?? [],
      ),
      cropRecommendations: List<String>.from(
        json['crop_recommendations'] as List? ?? [],
      ),
      sourceFileName: json['source_file_name'] as String?,
      isVerified: json['is_verified'] as bool? ?? true,
      isCurrent: json['is_current'] as bool? ?? true,
    );
  }

  static Map<String, dynamic> _soilHealthCardToMap(
    SoilHealthCard card, {
    required String fid,
    String? sourceFileUrl,
  }) {
    SoilNutrientReading? getNut(String name) {
      try {
        return card.nutrients.firstWhere(
          (n) => n.name.toLowerCase().contains(name.toLowerCase()),
        );
      } catch (_) {
        return null;
      }
    }

    return {
      'fid': fid,
      'fieldid': card.fieldId,
      'card_number': card.cardNumber,
      'sample_id': card.sampleId,
      'farmer_name': card.farmerName,
      'father_husband_name': card.fatherHusbandName,
      'village': card.village,
      'tehsil': card.tehsil,
      'district': card.district,
      'state': card.state,
      'total_land_holding': card.totalLandHolding,
      'registration_date': card.registrationDate?.toIso8601String(),
      'sample_date': card.sampleDate?.toIso8601String(),
      'upload_date': card.uploadDate.toIso8601String(),
      'soil_type': card.soilType,
      'soil_colour': card.soilColour,
      'soil_texture': card.soilTexture,
      'location': card.location,
      'ph': getNut('pH')?.value,
      'ec': getNut('EC')?.value,
      'organic_carbon': getNut('Organic Carbon')?.value,
      'nitrogen': getNut('Nitrogen')?.value,
      'phosphorus': getNut('Phosphorus')?.value,
      'potassium': getNut('Potassium')?.value,
      'sulphur': getNut('Sulphur')?.value,
      'zinc': getNut('Zinc')?.value,
      'iron': getNut('Iron')?.value,
      'copper': getNut('Copper')?.value,
      'magnesium': getNut('Magnesium')?.value,
      'boron': getNut('Boron')?.value,
      'nutrients_json': card.nutrients
          .map((nutrient) => nutrient.toJson())
          .toList(),
      'fertilizer_recommendations': card.fertilizerRecommendations,
      'nutrient_recommendations': card.nutrientRecommendations,
      'crop_recommendations': card.cropRecommendations,
      'source_file_name': card.sourceFileName,
      'source_file_url': sourceFileUrl,
      'is_verified': card.isVerified,
      'is_current': card.isCurrent,
    };
  }

  Future<Map<String, List<SoilHealthCard>>> _loadLocalCards() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final jsonString = prefs.getString(_storageKey);
      if (jsonString == null || jsonString.isEmpty) return {};
      final Map<String, dynamic> jsonMap =
          jsonDecode(jsonString) as Map<String, dynamic>;
      final Map<String, List<SoilHealthCard>> result = {};
      for (final entry in jsonMap.entries) {
        final List<dynamic> cardList = entry.value as List<dynamic>;
        result[entry.key] = cardList
            .map(
              (item) => SoilHealthCard.fromJson(item as Map<String, dynamic>),
            )
            .toList();
      }
      return result;
    } catch (_) {
      return {};
    }
  }
}
