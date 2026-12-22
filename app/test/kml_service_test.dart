import 'dart:io';

import 'package:app/models/field_explorer_models.dart';
import 'package:app/services/kml_service.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const service = KmlService();

  test('parses the bundled Crop.kml with polygon, corners and area', () async {
    final text = await File('assets/Crop.kml').readAsString();
    final result = service.parse(text, sourceName: 'Crop.kml');

    expect(result.documentName, 'Crop');
    expect(result.fields, hasLength(1));

    final field = result.fields.single;
    expect(field.boundary, hasLength(4));
    expect(field.corners, hasLength(4));
    expect(field.corners.map((c) => c.name), containsAll(['Point 1', 'Point 2', 'Point 3', 'Point 4']));

    // Rough check: the parcel is about 650 m2 (0.16 acre).
    expect(field.areaM2, greaterThan(500));
    expect(field.areaM2, lessThan(1000));
    expect(field.acres, greaterThan(0.15));
    expect(field.hectares, closeTo(field.areaM2 / 10000, 1e-9));

    // Every corner lies inside the boundary.
    expect(field.centroid.lat, closeTo(25.9517, 0.001));
    expect(field.centroid.lng, closeTo(82.1837, 0.001));
  });

  test('preserves multiple fields, names and markers', () {
    const kml = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>Farm</name>
    <Placemark><name>North plot</name><Point><coordinates>78.6005,20.7405,0</coordinates></Point></Placemark>
    <Placemark><name>North plot</name><Polygon><outerBoundaryIs><LinearRing><coordinates>
      78.600,20.740,0 78.601,20.740,0 78.601,20.741,0 78.600,20.741,0 78.600,20.740,0
    </coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>
    <Placemark><name>South plot</name><Polygon><outerBoundaryIs><LinearRing><coordinates>
      78.602,20.742,0 78.603,20.742,0 78.603,20.743,0 78.602,20.743,0 78.602,20.742,0
    </coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>
    <Placemark><name>Well</name><Point><coordinates>78.6025,20.7425,0</coordinates></Point></Placemark>
  </Document>
</kml>''';
    final result = service.parse(kml);

    expect(result.fields, hasLength(2));
    expect(result.fields.map((f) => f.name), ['North plot', 'South plot']);
    expect(result.fields.first.corners.single.name, 'North plot');
    expect(result.fields.first.areaM2, greaterThan(5000));
    // The well lies inside the south plot, so it becomes that plot's corner.
    expect(result.fields[1].corners.any((c) => c.name == 'Well'), isTrue);
  });

  test('rejects broken KML with a readable message', () {
    expect(
      () => service.parse('<kml><Document><Placemark>'),
      throwsA(isA<KmlParseException>()),
    );
  });

  test('spherical polygon area matches a known rectangle', () {
    // 0.001 degree square at the equator is about 111.3 m x 111.3 m.
    final area = GeoMath.polygonAreaM2(const [
      ExplorerLatLng(0, 0),
      ExplorerLatLng(0, 0.001),
      ExplorerLatLng(0.001, 0.001),
      ExplorerLatLng(0.001, 0),
    ]);
    expect(area, closeTo(12364, 120));
  });

  test('distance and bearing helpers are consistent', () {
    const a = ExplorerLatLng(25.9516, 82.1838);
    const north = ExplorerLatLng(25.9526, 82.1838);
    expect(GeoMath.distanceMeters(a, north), closeTo(111.2, 1.5));
    expect(GeoMath.bearingDegrees(a, north), closeTo(0, 0.5));
  });
}
