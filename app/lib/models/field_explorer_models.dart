import 'dart:math' as math;

import 'package:flutter/material.dart';

/// A latitude/longitude pair used by the offline field explorer.
///
/// Coordinates are stored in SQLite as JSON so the same model can be rendered
/// on the MapLibre canvas, used for GPS distance maths, and synced to the
/// backend without conversion loss.
class ExplorerLatLng {
  final double lat;
  final double lng;

  const ExplorerLatLng(this.lat, this.lng);

  factory ExplorerLatLng.fromJson(Map<String, dynamic> json) => ExplorerLatLng(
        (json['lat'] as num).toDouble(),
        ((json['lng'] ?? json['lon']) as num).toDouble(),
      );

  Map<String, dynamic> toJson() => {'lat': lat, 'lng': lng};

  List<double> toLngLat() => [lng, lat];

  @override
  String toString() => '${lat.toStringAsFixed(7)},${lng.toStringAsFixed(7)}';

  @override
  bool operator ==(Object other) =>
      other is ExplorerLatLng && other.lat == lat && other.lng == lng;

  @override
  int get hashCode => Object.hash(lat, lng);
}

/// A named corner of a field boundary (KML placemark or polygon vertex).
class FieldCorner {
  final String name;
  final ExplorerLatLng position;

  const FieldCorner({required this.name, required this.position});

  factory FieldCorner.fromJson(Map<String, dynamic> json) => FieldCorner(
        name: (json['name'] as String?) ?? 'Corner',
        position: ExplorerLatLng.fromJson(
          Map<String, dynamic>.from(json['position'] as Map? ?? const {}),
        ),
      );

  Map<String, dynamic> toJson() => {
        'name': name,
        'position': position.toJson(),
      };
}

/// One imported KML field with a closed boundary.
class ExplorerField {
  final String id;
  final String name;
  final String? cropName;
  final double areaM2;
  final List<ExplorerLatLng> boundary;
  final List<FieldCorner> corners;
  final String? sourceName;
  final DateTime createdAt;
  final DateTime updatedAt;
  final String syncState; // pending | synced | local

  const ExplorerField({
    required this.id,
    required this.name,
    this.cropName,
    required this.areaM2,
    required this.boundary,
    this.corners = const [],
    this.sourceName,
    required this.createdAt,
    required this.updatedAt,
    this.syncState = 'pending',
  });

  double get acres => areaM2 / 4046.8564224;
  double get hectares => areaM2 / 10000.0;

  ExplorerLatLng get centroid {
    if (boundary.isEmpty) return const ExplorerLatLng(0, 0);
    var lat = 0.0;
    var lng = 0.0;
    for (final p in boundary) {
      lat += p.lat;
      lng += p.lng;
    }
    return ExplorerLatLng(lat / boundary.length, lng / boundary.length);
  }

  ExplorerBounds get bounds => ExplorerBounds.fromPoints(boundary.isEmpty
      ? [centroid]
      : boundary);

  ExplorerField copyWith({
    String? name,
    String? cropName,
    double? areaM2,
    List<ExplorerLatLng>? boundary,
    List<FieldCorner>? corners,
    String? sourceName,
    DateTime? updatedAt,
    String? syncState,
  }) =>
      ExplorerField(
        id: id,
        name: name ?? this.name,
        cropName: cropName ?? this.cropName,
        areaM2: areaM2 ?? this.areaM2,
        boundary: boundary ?? this.boundary,
        corners: corners ?? this.corners,
        sourceName: sourceName ?? this.sourceName,
        createdAt: createdAt,
        updatedAt: updatedAt ?? this.updatedAt,
        syncState: syncState ?? this.syncState,
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'name': name,
        'crop_name': cropName,
        'area_m2': areaM2,
        'boundary': boundary.map((p) => p.toJson()).toList(),
        'corners': corners.map((c) => c.toJson()).toList(),
        'source_name': sourceName,
        'created_at': createdAt.toIso8601String(),
        'updated_at': updatedAt.toIso8601String(),
        'sync_state': syncState,
      };

  factory ExplorerField.fromJson(Map<String, dynamic> json) => ExplorerField(
        id: json['id'] as String,
        name: (json['name'] as String?) ?? 'Field',
        cropName: json['crop_name'] as String?,
        areaM2: (json['area_m2'] as num?)?.toDouble() ?? 0,
        boundary: ((json['boundary'] as List?) ?? const [])
            .map((e) => ExplorerLatLng.fromJson(
                  Map<String, dynamic>.from(e as Map),
                ))
            .toList(),
        corners: ((json['corners'] as List?) ?? const [])
            .map((e) => FieldCorner.fromJson(
                  Map<String, dynamic>.from(e as Map),
                ))
            .toList(),
        sourceName: json['source_name'] as String?,
        createdAt:
            DateTime.tryParse('${json['created_at']}') ?? DateTime.now(),
        updatedAt:
            DateTime.tryParse('${json['updated_at']}') ?? DateTime.now(),
        syncState: (json['sync_state'] as String?) ?? 'synced',
      );

  /// Payload used by `POST /v1/explorer/sync`.
  Map<String, dynamic> toSyncJson() => {
        'id': id,
        'name': name,
        'crop_name': cropName,
        'area_m2': areaM2,
        'boundary_geojson': {
          'type': 'Polygon',
          'coordinates': [
            if (boundary.isNotEmpty)
              [
                ...boundary.map((p) => p.toLngLat()),
                boundary.first.toLngLat(),
              ]
          ],
        },
        'corners_geojson': corners
            .map((c) => {
                  'name': c.name,
                  'lat': c.position.lat,
                  'lng': c.position.lng,
                })
            .toList(),
        'source_name': sourceName,
        'updated_at': updatedAt.toUtc().toIso8601String(),
      };
}

/// Minimal bounds helper shared by map fitting and tile downloads.
class ExplorerBounds {
  final double south;
  final double west;
  final double north;
  final double east;

  const ExplorerBounds({
    required this.south,
    required this.west,
    required this.north,
    required this.east,
  });

  factory ExplorerBounds.fromPoints(List<ExplorerLatLng> points) {
    if (points.isEmpty) {
      return const ExplorerBounds(south: 0, west: 0, north: 0, east: 0);
    }
    var south = points.first.lat;
    var north = points.first.lat;
    var west = points.first.lng;
    var east = points.first.lng;
    for (final p in points) {
      if (p.lat < south) south = p.lat;
      if (p.lat > north) north = p.lat;
      if (p.lng < west) west = p.lng;
      if (p.lng > east) east = p.lng;
    }
    return ExplorerBounds(
      south: south,
      west: west,
      north: north,
      east: east,
    );
  }

  ExplorerBounds padded(double factor) {
    final latPad = math.max((north - south) * factor, 0.00015);
    final lngPad = math.max((east - west) * factor, 0.00015);
    return ExplorerBounds(
      south: south - latPad,
      west: west - lngPad,
      north: north + latPad,
      east: east + lngPad,
    );
  }

  Map<String, dynamic> toJson() =>
      {'south': south, 'west': west, 'north': north, 'east': east};
}

/// Categories a farmer can place inside a field boundary.
enum NodeCategory {
  disease,
  pest,
  lowVegetation,
  suspicious,
  water,
  healthy,
  custom,
}

extension NodeCategoryX on NodeCategory {
  String get key => name;

  String get label {
    switch (this) {
      case NodeCategory.disease:
        return 'Disease sign';
      case NodeCategory.pest:
        return 'Pest sign';
      case NodeCategory.lowVegetation:
        return 'Low vegetation';
      case NodeCategory.suspicious:
        return 'Suspicious area';
      case NodeCategory.water:
        return 'Water / logging';
      case NodeCategory.healthy:
        return 'Healthy crop';
      case NodeCategory.custom:
        return 'Custom note';
    }
  }

  String get shortLabel {
    switch (this) {
      case NodeCategory.disease:
        return 'Disease';
      case NodeCategory.pest:
        return 'Pest';
      case NodeCategory.lowVegetation:
        return 'Low growth';
      case NodeCategory.suspicious:
        return 'Suspicious';
      case NodeCategory.water:
        return 'Water';
      case NodeCategory.healthy:
        return 'Healthy';
      case NodeCategory.custom:
        return 'Custom';
    }
  }

  IconData get icon {
    switch (this) {
      case NodeCategory.disease:
        return Icons.coronavirus_rounded;
      case NodeCategory.pest:
        return Icons.pest_control_rounded;
      case NodeCategory.lowVegetation:
        return Icons.grass_rounded;
      case NodeCategory.suspicious:
        return Icons.report_problem_rounded;
      case NodeCategory.water:
        return Icons.water_drop_rounded;
      case NodeCategory.healthy:
        return Icons.eco_rounded;
      case NodeCategory.custom:
        return Icons.push_pin_rounded;
    }
  }

  Color get color {
    switch (this) {
      case NodeCategory.disease:
        return const Color(0xFFE53935);
      case NodeCategory.pest:
        return const Color(0xFFFB8C00);
      case NodeCategory.lowVegetation:
        return const Color(0xFFF9A825);
      case NodeCategory.suspicious:
        return const Color(0xFFD81B60);
      case NodeCategory.water:
        return const Color(0xFF1E88E5);
      case NodeCategory.healthy:
        return const Color(0xFF43A047);
      case NodeCategory.custom:
        return const Color(0xFF6D4C41);
    }
  }

  /// Suspicious and water nodes get an area overlay as well as a marker.
  bool get isArea =>
      this == NodeCategory.disease ||
      this == NodeCategory.pest ||
      this == NodeCategory.lowVegetation ||
      this == NodeCategory.suspicious ||
      this == NodeCategory.water;

  String get group {
    switch (this) {
      case NodeCategory.disease:
      case NodeCategory.pest:
      case NodeCategory.lowVegetation:
      case NodeCategory.suspicious:
        return 'suspicious';
      case NodeCategory.water:
        return 'water';
      case NodeCategory.healthy:
        return 'healthy';
      case NodeCategory.custom:
        return 'custom';
    }
  }

  static NodeCategory fromKey(String? key) => NodeCategory.values.firstWhere(
        (c) => c.name == key,
        orElse: () => NodeCategory.custom,
      );
}

/// A farmer-created observation dropped on the field map.
class ExplorerNode {
  final String id;
  final String fieldId;
  final String name;
  final NodeCategory category;
  final String? description;
  final ExplorerLatLng position;
  final double radiusM;
  final String? photoPath;
  final DateTime createdAt;
  final DateTime updatedAt;
  final String syncState;

  const ExplorerNode({
    required this.id,
    required this.fieldId,
    required this.name,
    required this.category,
    this.description,
    required this.position,
    this.radiusM = 8,
    this.photoPath,
    required this.createdAt,
    required this.updatedAt,
    this.syncState = 'pending',
  });

  ExplorerNode copyWith({
    String? name,
    NodeCategory? category,
    String? description,
    ExplorerLatLng? position,
    double? radiusM,
    String? photoPath,
    DateTime? updatedAt,
    String? syncState,
  }) =>
      ExplorerNode(
        id: id,
        fieldId: fieldId,
        name: name ?? this.name,
        category: category ?? this.category,
        description: description ?? this.description,
        position: position ?? this.position,
        radiusM: radiusM ?? this.radiusM,
        photoPath: photoPath ?? this.photoPath,
        createdAt: createdAt,
        updatedAt: updatedAt ?? this.updatedAt,
        syncState: syncState ?? this.syncState,
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'field_id': fieldId,
        'name': name,
        'category': category.name,
        'description': description,
        'lat': position.lat,
        'lng': position.lng,
        'radius_m': radiusM,
        'photo_path': photoPath,
        'created_at': createdAt.toIso8601String(),
        'updated_at': updatedAt.toIso8601String(),
        'sync_state': syncState,
      };

  factory ExplorerNode.fromJson(Map<String, dynamic> json) => ExplorerNode(
        id: json['id'] as String,
        fieldId: (json['field_id'] as String?) ?? '',
        name: (json['name'] as String?) ?? 'Note',
        category: NodeCategoryX.fromKey(json['category'] as String?),
        description: json['description'] as String?,
        position: ExplorerLatLng(
          (json['lat'] as num).toDouble(),
          (json['lng'] as num).toDouble(),
        ),
        radiusM: (json['radius_m'] as num?)?.toDouble() ?? 8,
        photoPath: json['photo_path'] as String?,
        createdAt:
            DateTime.tryParse('${json['created_at']}') ?? DateTime.now(),
        updatedAt:
            DateTime.tryParse('${json['updated_at']}') ?? DateTime.now(),
        syncState: (json['sync_state'] as String?) ?? 'synced',
      );

  Map<String, dynamic> toSyncJson() => {
        'id': id,
        'field_id': fieldId,
        'name': name,
        'category': category.name,
        'description': description,
        'lat': position.lat,
        'lng': position.lng,
        'radius_m': radiusM,
        'photo_path': photoPath,
        'updated_at': updatedAt.toUtc().toIso8601String(),
      };
}

/// Great-circle helpers. Straight-line navigation only: no road routing.
class GeoMath {
  static const double earthRadiusM = 6371008.8;

  static double distanceMeters(ExplorerLatLng a, ExplorerLatLng b) {
    final lat1 = _rad(a.lat);
    final lat2 = _rad(b.lat);
    final dLat = lat2 - lat1;
    final dLng = _rad(b.lng - a.lng);
    final h = math.sin(dLat / 2) * math.sin(dLat / 2) +
        math.cos(lat1) * math.cos(lat2) * math.sin(dLng / 2) * math.sin(dLng / 2);
    return 2 * earthRadiusM * math.asin(math.min(1, math.sqrt(h)));
  }

  /// Initial bearing in degrees (0 = north, clockwise).
  static double bearingDegrees(ExplorerLatLng from, ExplorerLatLng to) {
    final lat1 = _rad(from.lat);
    final lat2 = _rad(to.lat);
    final dLng = _rad(to.lng - from.lng);
    final y = math.sin(dLng) * math.cos(lat2);
    final x = math.cos(lat1) * math.sin(lat2) -
        math.sin(lat1) * math.cos(lat2) * math.cos(dLng);
    return (math.atan2(y, x) * 180 / math.pi + 360) % 360;
  }

  /// Spherical polygon area in square metres (WGS84 mean radius).
  static double polygonAreaM2(List<ExplorerLatLng> points) {
    if (points.length < 3) return 0;
    const radius = 6378137.0;
    var total = 0.0;
    for (var i = 0; i < points.length; i++) {
      final p1 = points[i];
      final p2 = points[(i + 1) % points.length];
      total += _rad(p2.lng - p1.lng) *
          (2 + math.sin(_rad(p1.lat)) + math.sin(_rad(p2.lat)));
    }
    return (total * radius * radius / 2).abs();
  }

  static double _rad(double degrees) => degrees * math.pi / 180;
}

String formatArea(double acres, double hectares, {bool preferAcres = true}) {
  final value = preferAcres ? acres : hectares;
  final unit = preferAcres ? 'acres' : 'hectares';
  final decimals = value >= 10 ? 1 : 2;
  return '${value.toStringAsFixed(decimals)} $unit';
}
