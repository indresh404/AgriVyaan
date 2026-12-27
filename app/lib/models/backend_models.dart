import 'soil_health_card.dart';

class CropModel {
  final String id;
  final int fieldId;
  final String? fieldName;
  final String cropName;
  final String? variety;
  final String? sowingDate;
  final String? expectedHarvestDate;
  final String growthStage;
  final String status;
  final String? notes;
  final String? createdAt;
  final String? updatedAt;

  const CropModel({
    required this.id,
    required this.fieldId,
    this.fieldName,
    required this.cropName,
    this.variety,
    this.sowingDate,
    this.expectedHarvestDate,
    this.growthStage = 'Germination',
    this.status = 'active',
    this.notes,
    this.createdAt,
    this.updatedAt,
  });

  static int _toInt(dynamic v, {int fallback = 0}) {
    if (v is int) return v;
    if (v is num) return v.toInt();
    return int.tryParse('$v') ?? fallback;
  }

  static String? _dateOnly(dynamic v) {
    if (v == null) return null;
    final s = v.toString().trim();
    if (s.isEmpty) return null;
    return s.length >= 10 ? s.substring(0, 10) : s;
  }

  factory CropModel.fromJson(Map<String, dynamic> json) {
    return CropModel(
      id: (json['id'] ?? '').toString(),
      fieldId: _toInt(json['field_id']),
      fieldName: json['field_name']?.toString(),
      cropName: (json['crop_name'] ?? 'Crop').toString(),
      variety: (json['variety'] == null || json['variety'].toString().isEmpty)
          ? null
          : json['variety'].toString(),
      sowingDate: _dateOnly(json['sowing_date']),
      expectedHarvestDate: _dateOnly(json['expected_harvest_date']),
      growthStage: (json['growth_stage'] ?? 'Germination').toString(),
      status: (json['status'] ?? 'active').toString(),
      notes: (json['notes'] == null || json['notes'].toString().isEmpty)
          ? null
          : json['notes'].toString(),
      createdAt: json['created_at']?.toString(),
      updatedAt: json['updated_at']?.toString(),
    );
  }

  Map<String, dynamic> toCreatePayload() => {
        'field_id': fieldId,
        'crop_name': cropName,
        if (variety != null && variety!.isNotEmpty) 'variety': variety,
        if (sowingDate != null && sowingDate!.isNotEmpty) 'sowing_date': sowingDate,
        if (expectedHarvestDate != null && expectedHarvestDate!.isNotEmpty)
          'expected_harvest_date': expectedHarvestDate,
        'growth_stage': growthStage,
        'status': status,
        if (notes != null && notes!.isNotEmpty) 'notes': notes,
      };
}

class SuggestionModel {
  final String id;
  final int? fieldId;
  final String? cropId;
  final String title;
  final String description;
  final String category;
  final String priority;
  final String status;
  final String? createdAt;
  final String? updatedAt;

  const SuggestionModel({
    required this.id,
    this.fieldId,
    this.cropId,
    required this.title,
    required this.description,
    this.category = 'general',
    this.priority = 'medium',
    this.status = 'open',
    this.createdAt,
    this.updatedAt,
  });

  factory SuggestionModel.fromJson(Map<String, dynamic> json) {
    int? fieldId;
    final rawField = json['field_id'];
    if (rawField is int) {
      fieldId = rawField;
    } else if (rawField != null) {
      fieldId = int.tryParse(rawField.toString());
    }
    return SuggestionModel(
      id: (json['id'] ?? '').toString(),
      fieldId: fieldId,
      cropId: json['crop_id']?.toString(),
      title: (json['title'] ?? 'Suggestion').toString(),
      description: (json['description'] ?? '').toString(),
      category: (json['category'] ?? 'general').toString(),
      priority: (json['priority'] ?? 'medium').toString(),
      status: (json['status'] ?? 'open').toString(),
      createdAt: json['created_at']?.toString(),
      updatedAt: json['updated_at']?.toString(),
    );
  }

  SuggestionModel copyWith({String? status}) => SuggestionModel(
        id: id,
        fieldId: fieldId,
        cropId: cropId,
        title: title,
        description: description,
        category: category,
        priority: priority,
        status: status ?? this.status,
        createdAt: createdAt,
        updatedAt: updatedAt,
      );
}

/// Mapping between the backend `soil_health` rows and the existing
/// [SoilHealthCard] model used by the soil report screens.
class SoilReportMapper {
  static const List<(String, String, String, NutrientCategory)> _defs = [
    ('pH', 'ph', '', NutrientCategory.soilProperty),
    ('Organic Carbon', 'organic_carbon', '%', NutrientCategory.soilProperty),
    ('Nitrogen (N)', 'nitrogen', 'kg/ha', NutrientCategory.macronutrient),
    ('Phosphorus (P)', 'phosphorus', 'kg/ha', NutrientCategory.macronutrient),
    ('Potassium (K)', 'potassium', 'kg/ha', NutrientCategory.macronutrient),
  ];

  static double? _num(dynamic v) {
    if (v is num) return v.toDouble();
    return double.tryParse('$v');
  }

  static NutrientStatus _statusFor(String key, double value) {
    if (key == 'ph') {
      if (value < 6.0) return NutrientStatus.low;
      if (value > 8.5) return NutrientStatus.high;
      return NutrientStatus.normal;
    }
    if (key == 'organic_carbon') {
      return value < 0.5 ? NutrientStatus.low : NutrientStatus.normal;
    }
    if (key == 'nitrogen' || key == 'phosphorus' || key == 'potassium') {
      return value < 30 ? NutrientStatus.low : NutrientStatus.normal;
    }
    return NutrientStatus.normal;
  }

  static SoilHealthCard fromBackendRow(Map<String, dynamic> row) {
    final fieldId = (row['fieldid'] ?? row['field_id'] ?? '').toString();
    final uploadDate = DateTime.tryParse(
          (row['created_at'] ?? row['updated_at'] ?? '').toString(),
        ) ??
        DateTime.now();
    final nutrients = <SoilNutrientReading>[];
    for (final (label, key, unit, category) in _defs) {
      final val = _num(row[key]);
      if (val != null) {
        nutrients.add(
          SoilNutrientReading(
            name: label,
            value: val,
            unit: unit,
            status: _statusFor(key, val),
            category: category,
          ),
        );
      }
    }
    final isVerified = row['is_verified'] == true;
    return SoilHealthCard(
      id: (row['soil_id'] ?? '').toString(),
      fieldId: fieldId,
      farmerName: row['farmer_name']?.toString(),
      uploadDate: uploadDate,
      location: row['field_name']?.toString(),
      nutrients: nutrients,
      sourceFileName: (row['report_url'] ?? row['image_url'])?.toString(),
      isVerified: isVerified,
      isCurrent: isVerified,
    );
  }

  /// Builds the backend `/soil` payload from a [SoilHealthCard].
  /// Only nutrient readings that actually exist on the card are sent.
  static Map<String, dynamic> toBackendPayload(
    int fieldid,
    SoilHealthCard card, {
    String? source,
  }) {
    double? find(String name) {
      for (final n in card.nutrients) {
        if (n.name == name) return n.value;
      }
      return null;
    }

    final payload = <String, dynamic>{
      'fieldid': fieldid,
      'source': source ?? (card.sourceFileName != null ? 'ocr' : 'manual'),
      if (card.sourceFileName != null) 'raw_text': 'source_file: ${card.sourceFileName}',
    };
    void add(String key, String label) {
      final v = find(label);
      if (v != null) payload[key] = v;
    }

    add('ph', 'pH');
    add('nitrogen', 'Nitrogen (N)');
    add('phosphorus', 'Phosphorus (P)');
    add('potassium', 'Potassium (K)');
    add('organic_carbon', 'Organic Carbon');
    return payload;
  }

  /// Converts a card into the payload used by `PATCH /soil/{soil_id}`.
  static Map<String, dynamic> toUpdatePayload(SoilHealthCard card) {
    final created = toBackendPayload(int.tryParse(card.fieldId) ?? 0, card);
    created.remove('source');
    created.remove('raw_text');
    if (created['fieldid'] == 0) created.remove('fieldid');
    return created;
  }
}
