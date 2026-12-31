import 'package:flutter_test/flutter_test.dart';
import 'package:app/models/field_inquiry.dart';

void main() {
  test('FieldInquiry and InquiryDetail deserialize backend payload accurately', () {
    final detail = InquiryDetail.fromJson({
      'inquiry': {
        'id': 'inq-12345678',
        'field_id': 101,
        'field_name': 'North Plot',
        'crop_name': 'Potato',
        'zone_id': 'B5',
        'inquiry_type': 'conflicting_evidence',
        'title': 'Conflicting crop & soil signals in Zone B5',
        'description': 'Weak vegetation despite normal soil.',
        'trigger_reason': 'AgriVyaan noticed declining vegetation in Zone B5.',
        'priority': 'high',
        'status': 'awaiting_verification',
        'latitude': 25.951,
        'longitude': 82.184,
        'location_accuracy': 4.5,
        'location_source': 'scan_gps',
        'reasoning_trace': [
          {'step': 1, 'stage': 'Aerial analysis', 'status': 'completed', 'detail': 'Anomaly 0.72'},
        ],
        'is_demo': true,
        'created_at': '2026-12-31T10:00:00Z',
        'updated_at': '2026-12-31T10:05:00Z',
      },
      'evidence': [
        {
          'id': 'ev-1',
          'evidence_type': 'camera_observation',
          'metric_name': 'Aerial anomaly score',
          'current_value': '0.72',
          'data_source': 'Stage 1 aerial vision',
          'evidence_summary': 'Aerial anomaly score is 0.72.',
        }
      ],
      'questions': [
        {
          'id': 'q-1',
          'question_key': 'insects_or_pests',
          'question_text': 'Have you noticed insects damaging the plants?',
          'question_order': 1,
          'farmer_explanation': 'Insects can weaken plants in Zone B5.',
          'operator_explanation': {'why_generated': 'Soil does not explain drop.', 'evidence_values': []},
          'answer_options': ['Yes', 'No', 'Not sure', 'Not applicable'],
        }
      ],
      'response_comparison': [
        {
          'question_id': 'q-1',
          'question_text': 'Have you noticed insects damaging the plants?',
          'farmer_response': {
            'id': 'r-1',
            'question_id': 'q-1',
            'submitted_by': 'u-1',
            'submitted_by_role': 'farmer',
            'selected_answer': 'No',
            'submitted_at': '2026-12-31T10:02:00Z',
          },
          'operator_response': {
            'id': 'r-2',
            'question_id': 'q-1',
            'submitted_by': 'u-2',
            'submitted_by_role': 'operator',
            'selected_answer': 'Yes',
            'submitted_at': '2026-12-31T10:04:00Z',
          },
          'has_conflict': true,
        }
      ],
      'attachments': [],
      'timeline': [
        {
          'id': 'a-1',
          'actor_role': 'ai',
          'action_type': 'inquiry_created',
          'event_source': 'ai',
          'reason': 'Conflicting evidence',
          'created_at': '2026-12-31T10:00:00Z',
        }
      ],
    });

    expect(detail.inquiry.zoneId, 'B5');
    expect(detail.inquiry.hasLocation, isTrue);
    expect(detail.inquiry.reasoningTrace.length, 1);
    expect(detail.evidence.length, 1);
    expect(detail.questions.length, 1);
    expect(detail.comparisons.first.hasConflict, isTrue);
    expect(detail.timeline.first.actionType, 'inquiry_created');
  });
}
