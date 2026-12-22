import 'dart:convert';
import 'dart:math' as math;

import 'package:xml/xml.dart';

import '../models/field_explorer_models.dart';

/// Result of parsing a KML document.
class KmlImportResult {
  final String documentName;
  final List<ExplorerField> fields;
  final List<ExplorerNode> looseMarkers;

  const KmlImportResult({
    required this.documentName,
    required this.fields,
    this.looseMarkers = const [],
  });

  bool get hasGeometry => fields.isNotEmpty;
}

/// Parses KML (Google My Maps export) without any network dependency.
///
/// Only geometry and names are read. Styles, icons and remote images are
/// ignored, so an exported KML can be imported fully offline.
class KmlService {
  const KmlService();

  KmlImportResult parse(String source, {String? sourceName}) {
    final XmlDocument doc;
    try {
      doc = XmlDocument.parse(source);
    } on XmlException catch (error) {
      throw KmlParseException('This file is not valid KML: ${error.message}');
    }

    final document = _firstLocal(doc.rootElement, 'Document') ?? doc.rootElement;
    final documentName = _childText(document, 'name')?.trim().isNotEmpty == true
        ? _childText(document, 'name')!.trim()
        : (sourceName ?? 'Imported KML');

    final placemarks = doc.rootElement.descendants
        .whereType<XmlElement>()
        .where((e) => e.name.local == 'Placemark')
        .toList();

    final polygons = <_RawPolygon>[];
    final markers = <FieldCorner>[];

    for (final placemark in placemarks) {
      final name = _childText(placemark, 'name')?.trim();
      final description = _childText(placemark, 'description')?.trim();

      for (final polygon in placemark.descendants
          .whereType<XmlElement>()
          .where((e) => e.name.local == 'Polygon')) {
        final outer = _firstLocal(polygon, 'outerBoundaryIs');
        final ring = outer == null ? null : _firstLocal(outer, 'LinearRing');
        final coordinates = ring == null ? null : _childText(ring, 'coordinates');
        final points = _parseCoordinateList(coordinates);
        if (points.length >= 3) {
          polygons.add(_RawPolygon(
            name: name,
            description: description,
            points: _normaliseRing(points),
          ));
        }
      }

      for (final point in placemark.descendants
          .whereType<XmlElement>()
          .where((e) => e.name.local == 'Point')) {
        final coordinates = _childText(point, 'coordinates');
        final parsed = _parseCoordinateList(coordinates);
        if (parsed.isNotEmpty) {
          markers.add(FieldCorner(
            name: name?.isNotEmpty == true ? name! : 'Marker',
            position: parsed.first,
          ));
        }
      }
    }

    final now = DateTime.now();
    final fields = <ExplorerField>[];
    final usedMarkerIndexes = <int>{};

    for (var index = 0; index < polygons.length; index++) {
      final polygon = polygons[index];
      final rawName = polygon.name?.trim();
      final name = _cleanFieldName(
        rawName == null || rawName.isEmpty ? null : rawName,
        index,
        documentName,
      );

      // Corners: prefer KML placemarks that fall inside the polygon; fall back
      // to the polygon vertices so every boundary always exposes its corners.
      final corners = <FieldCorner>[];
      for (var m = 0; m < markers.length; m++) {
        if (usedMarkerIndexes.contains(m)) continue;
        if (_nearPolygon(markers[m].position, polygon.points)) {
          corners.add(FieldCorner(
            name: markers[m].name,
            position: markers[m].position,
          ));
          usedMarkerIndexes.add(m);
        }
      }
      if (corners.isEmpty) {
        for (var v = 0; v < polygon.points.length; v++) {
          corners.add(FieldCorner(
            name: 'Corner ${v + 1}',
            position: polygon.points[v],
          ));
        }
      } else {
        // Keep the order used on the map, stable by angle around the centroid.
        final centroid = _centroid(polygon.points);
        corners.sort((a, b) => _angle(centroid, a.position)
            .compareTo(_angle(centroid, b.position)));
      }

      final areaM2 = GeoMath.polygonAreaM2(polygon.points);
      final id = 'kml_${_stableHash('$documentName|$name|${polygon.points.first}|${areaM2.round()}')}';

      fields.add(ExplorerField(
        id: id,
        name: name,
        areaM2: areaM2,
        boundary: polygon.points,
        corners: corners,
        sourceName: sourceName ?? documentName,
        createdAt: now,
        updatedAt: now,
      ));
    }

    // Markers outside every polygon are preserved as custom notes so no KML
    // information is silently dropped.
    final looseMarkers = <ExplorerNode>[];
    for (var m = 0; m < markers.length; m++) {
      if (usedMarkerIndexes.contains(m)) continue;
      final marker = markers[m];
      final owner = fields.where(
        (f) => GeoMath.distanceMeters(f.centroid, marker.position) < 500,
      );
      if (owner.isEmpty) continue;
      looseMarkers.add(ExplorerNode(
        id: 'kml_note_${_stableHash('${owner.first.id}|${marker.name}|${marker.position}')}',
        fieldId: owner.first.id,
        name: marker.name,
        category: NodeCategory.custom,
        description: 'Imported from $documentName',
        position: marker.position,
        createdAt: now,
        updatedAt: now,
      ));
    }

    return KmlImportResult(
      documentName: documentName,
      fields: fields,
      looseMarkers: looseMarkers,
    );
  }

  // ---------------------------------------------------------------------------
  // Helpers
  // ---------------------------------------------------------------------------

  XmlElement? _firstLocal(XmlElement parent, String localName) {
    for (final child in parent.descendants.whereType<XmlElement>()) {
      if (child.name.local == localName) return child;
    }
    return null;
  }

  String? _childText(XmlElement parent, String localName) {
    for (final child in parent.childElements) {
      if (child.name.local == localName) return child.innerText;
    }
    return null;
  }

  List<ExplorerLatLng> _parseCoordinateList(String? raw) {
    if (raw == null) return const [];
    final points = <ExplorerLatLng>[];
    for (final line in raw.split(RegExp(r'\s+'))) {
      final token = line.trim();
      if (token.isEmpty) continue;
      final parts = token.split(',');
      if (parts.length < 2) continue;
      final lng = double.tryParse(parts[0]);
      final lat = double.tryParse(parts[1]);
      if (lat == null || lng == null) continue;
      if (lat.abs() > 90 || lng.abs() > 180) continue;
      points.add(ExplorerLatLng(lat, lng));
    }
    return points;
  }

  List<ExplorerLatLng> _normaliseRing(List<ExplorerLatLng> ring) {
    final result = <ExplorerLatLng>[];
    for (final point in ring) {
      if (result.isEmpty || result.last != point) result.add(point);
    }
    if (result.length > 1 && result.first == result.last) {
      result.removeLast();
    }
    return result;
  }

  String _cleanFieldName(String? raw, int index, String documentName) {
    final name = (raw ?? '').trim();
    if (name.isEmpty || name.toLowerCase() == 'crop area') {
      final doc = documentName.trim();
      return doc.isEmpty ? 'Field ${index + 1}' : doc;
    }
    return name;
  }

  ExplorerLatLng _centroid(List<ExplorerLatLng> points) {
    var lat = 0.0;
    var lng = 0.0;
    for (final p in points) {
      lat += p.lat;
      lng += p.lng;
    }
    return ExplorerLatLng(lat / points.length, lng / points.length);
  }

  double _angle(ExplorerLatLng centre, ExplorerLatLng point) => math.atan2(
        point.lng - centre.lng,
        point.lat - centre.lat,
      );

  /// True when the point is inside the ring or within ~3 m of its edge.
  /// Google My Maps often exports corners a few centimetres off the polygon.
  bool _nearPolygon(ExplorerLatLng point, List<ExplorerLatLng> polygon) {
    if (_pointInPolygon(point, polygon)) return true;
    for (var i = 0; i < polygon.length; i++) {
      final a = polygon[i];
      final b = polygon[(i + 1) % polygon.length];
      if (_distanceToSegmentMeters(point, a, b) <= 3.0) return true;
    }
    return false;
  }

  double _distanceToSegmentMeters(
    ExplorerLatLng p,
    ExplorerLatLng a,
    ExplorerLatLng b,
  ) {
    final metersPerLat = 110540.0;
    final metersPerLng = 111320.0 * math.cos(p.lat * math.pi / 180).abs();
    final ax = (a.lng - p.lng) * metersPerLng;
    final ay = (a.lat - p.lat) * metersPerLat;
    final bx = (b.lng - p.lng) * metersPerLng;
    final by = (b.lat - p.lat) * metersPerLat;
    final dx = bx - ax;
    final dy = by - ay;
    final lengthSquared = dx * dx + dy * dy;
    if (lengthSquared == 0) return math.sqrt(ax * ax + ay * ay);
    var t = -(ax * dx + ay * dy) / lengthSquared;
    t = t.clamp(0.0, 1.0);
    final cx = ax + t * dx;
    final cy = ay + t * dy;
    return math.sqrt(cx * cx + cy * cy);
  }

  bool _pointInPolygon(ExplorerLatLng point, List<ExplorerLatLng> polygon) {
    var inside = false;
    for (var i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
      final xi = polygon[i].lng;
      final yi = polygon[i].lat;
      final xj = polygon[j].lng;
      final yj = polygon[j].lat;
      final intersects = ((yi > point.lat) != (yj > point.lat)) &&
          (point.lng <
              (xj - xi) * (point.lat - yi) / ((yj - yi) == 0 ? 1e-12 : (yj - yi)) +
                  xi);
      if (intersects) inside = !inside;
    }
    return inside;
  }

  String _stableHash(String input) {
    var hash = 0x811c9dc5;
    for (final unit in utf8.encode(input)) {
      hash ^= unit;
      hash = (hash * 0x01000193) & 0x7fffffff;
    }
    return hash.toRadixString(16).padLeft(8, '0');
  }
}

class KmlParseException implements Exception {
  final String message;
  const KmlParseException(this.message);

  @override
  String toString() => message;
}

class _RawPolygon {
  final String? name;
  final String? description;
  final List<ExplorerLatLng> points;

  const _RawPolygon({
    this.name,
    this.description,
    required this.points,
  });
}
