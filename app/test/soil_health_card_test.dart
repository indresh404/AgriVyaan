import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:app/models/backend_models.dart';
import 'package:app/services/api_service.dart';
import 'package:app/models/soil_health_card.dart';
import 'package:app/services/app_state.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('SoilNutrientReading & Enums', () {
    test('NutrientStatus display names and serialization', () {
      expect(NutrientStatus.low.displayName, 'Low');
      expect(NutrientStatus.sufficient.displayName, 'Sufficient');
      expect(NutrientStatus.deficient.displayName, 'Deficient');
      expect(NutrientStatus.normal.displayName, 'Normal');

      expect(NutrientStatus.fromJson('low'), NutrientStatus.low);
      expect(NutrientStatus.fromJson('high'), NutrientStatus.high);
      expect(NutrientStatus.fromJson('unknown'), NutrientStatus.normal);
    });

    test('NutrientCategory display names and serialization', () {
      expect(NutrientCategory.soilProperty.displayName, 'Soil Properties');
      expect(NutrientCategory.macronutrient.displayName, 'Macronutrients');
      expect(NutrientCategory.secondaryNutrient.displayName, 'Secondary Nutrients');
      expect(NutrientCategory.micronutrient.displayName, 'Micronutrients');

      expect(NutrientCategory.fromJson('micronutrient'), NutrientCategory.micronutrient);
      expect(NutrientCategory.fromJson('unknown'), NutrientCategory.soilProperty);
    });

    test('SoilNutrientReading toJson and fromJson roundtrip', () {
      final reading = SoilNutrientReading(
        name: 'pH',
        value: 7.4,
        unit: 'pH',
        status: NutrientStatus.normal,
        category: NutrientCategory.soilProperty,
      );

      final json = reading.toJson();
      final restored = SoilNutrientReading.fromJson(json);

      expect(restored.name, 'pH');
      expect(restored.value, 7.4);
      expect(restored.unit, 'pH');
      expect(restored.status, NutrientStatus.normal);
      expect(restored.category, NutrientCategory.soilProperty);
    });
  });

  group('SoilHealthCard Model', () {
    test('toJson, fromJson, and JSON string roundtrip', () {
      final card = SoilHealthCard(
        id: 'test-card-1',
        fieldId: 'field_a',
        cardNumber: 'SHC-2026-TEST',
        sampleId: 'SMPL-001',
        farmerName: 'Ramesh Patel',
        village: 'Wardha',
        state: 'Maharashtra',
        uploadDate: DateTime(2026, 3, 1),
        sampleDate: DateTime(2026, 2, 15),
        registrationDate: DateTime(2026, 2, 10),
        soilType: 'Medium Black',
        isVerified: true,
        isCurrent: true,
        nutrients: [
          SoilNutrientReading(
            name: 'Available Nitrogen (N)',
            value: 248.0,
            unit: 'kg/ha',
            status: NutrientStatus.low,
            category: NutrientCategory.macronutrient,
          ),
          SoilNutrientReading(
            name: 'pH',
            value: 7.4,
            unit: '',
            status: NutrientStatus.normal,
            category: NutrientCategory.soilProperty,
          ),
        ],
        fertilizerRecommendations: ['Apply 50 kg Urea/ha'],
        cropRecommendations: ['Wheat', 'Gram'],
      );

      final json = card.toJson();
      final restored = SoilHealthCard.fromJson(json);

      expect(restored.id, 'test-card-1');
      expect(restored.fieldId, 'field_a');
      expect(restored.cardNumber, 'SHC-2026-TEST');
      expect(restored.farmerName, 'Ramesh Patel');
      expect(restored.isVerified, isTrue);
      expect(restored.isCurrent, isTrue);
      expect(restored.nutrients.length, 2);
      expect(restored.fertilizerRecommendations, ['Apply 50 kg Urea/ha']);
      expect(restored.cropRecommendations, ['Wheat', 'Gram']);

      // Check helper methods
      expect(restored.getNutrient('pH')?.value, 7.4);
      expect(restored.getNutrient('Available Nitrogen (N)')?.status, NutrientStatus.low);
      expect(restored.getNutrient('NonExistent'), isNull);

      final macros = restored.getNutrientsByCategory(NutrientCategory.macronutrient);
      expect(macros.length, 1);
      expect(macros.first.name, 'Available Nitrogen (N)');

      // String roundtrip
      final str = card.toJsonString();
      final fromStr = SoilHealthCard.fromJsonString(str);
      expect(fromStr.id, card.id);
    });

    test('copyWith properly modifies specified fields', () {
      final original = SoilHealthCard(
        id: 'orig-id',
        fieldId: 'field-1',
        uploadDate: DateTime(2026, 1, 1),
        isCurrent: false,
      );

      final copied = original.copyWith(isCurrent: true, farmerName: 'New Farmer');
      expect(copied.id, 'orig-id');
      expect(copied.fieldId, 'field-1');
      expect(copied.isCurrent, isTrue);
      expect(copied.farmerName, 'New Farmer');
    });
  });

  group('SoilReportMapper', () {
    test('maps backend soil row into a SoilHealthCard', () {
      final card = SoilReportMapper.fromBackendRow({
        'soil_id': 'soil-123',
        'fieldid': 5,
        'ph': 6.8,
        'nitrogen': 210,
        'is_verified': true,
        'created_at': '2026-02-01T10:00:00Z',
        'field_name': 'North Plot',
      });

      expect(card.id, 'soil-123');
      expect(card.fieldId, '5');
      expect(card.isVerified, isTrue);
      expect(card.isCurrent, isTrue);
      expect(card.location, 'North Plot');
      expect(card.getNutrient('pH')?.value, 6.8);
      expect(card.getNutrient('Nitrogen (N)')?.value, 210.0);
    });

    test('builds backend payload only from present nutrient readings', () {
      final card = SoilHealthCard(
        id: 'c1',
        fieldId: '5',
        uploadDate: DateTime(2026, 2, 1),
        nutrients: const [
          SoilNutrientReading(
            name: 'pH',
            value: 7.1,
            unit: '',
            status: NutrientStatus.normal,
            category: NutrientCategory.soilProperty,
          ),
        ],
      );

      final payload = SoilReportMapper.toBackendPayload(5, card);
      expect(payload['fieldid'], 5);
      expect(payload['ph'], 7.1);
      expect(payload.containsKey('nitrogen'), isFalse);
    });
  });

  group('AppState backend-only behavior', () {
    setUp(() {
      SharedPreferences.setMockInitialValues({});
    });

    test('starts logged out with no demo or seeded data', () {
      final appState = AppState();

      expect(appState.isLoggedIn, isFalse);
      expect(appState.isDemoMode, isFalse);
      expect(appState.fields, isEmpty);
      expect(appState.crops, isEmpty);
      expect(appState.suggestions, isEmpty);
      expect(appState.soilHealthCards, isEmpty);
      expect(appState.getCardsForField('demo_field_a'), isEmpty);
      expect(appState.getCurrentCardForField('demo_field_a'), isNull);
    });

    test('rejects soil save for an invalid field id instead of faking a save', () async {
      final appState = AppState();
      final card = SoilHealthCard(
        id: 'local-1',
        fieldId: 'field_b',
        uploadDate: DateTime.now(),
      );

      await expectLater(
        appState.addSoilHealthCard('field_b', card),
        throwsA(isA<ApiException>()),
      );
      expect(appState.getCardsForField('field_b'), isEmpty);
    });
  });
}
