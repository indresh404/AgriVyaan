/// Models for the AgriVyaan Field Inquiry Engine.
class InquirySummaryCounts {
  final int total;
  final int pending;
  final int assigned;
  final int inProgress;
  final int awaitingVerification;
  final int highPriority;
  final int inspected;
  final int resolved;
  final int archived;

  const InquirySummaryCounts({
    this.total = 0,
    this.pending = 0,
    this.assigned = 0,
    this.inProgress = 0,
    this.awaitingVerification = 0,
    this.highPriority = 0,
    this.inspected = 0,
    this.resolved = 0,
    this.archived = 0,
  });

  factory InquirySummaryCounts.fromJson(Map<String, dynamic> json) {
    int i(String k) => (json[k] is num) ? (json[k] as num).toInt() : 0;
    return InquirySummaryCounts(
      total: i('total'),
      pending: i('pending'),
      assigned: i('assigned'),
      inProgress: i('in_progress'),
      awaitingVerification: i('awaiting_verification'),
      highPriority: i('high_priority'),
      inspected: i('inspected'),
      resolved: i('resolved'),
      archived: i('archived'),
    );
  }
}

class ReasoningTraceStep {
  final int step;
  final String stage;
  final String status;
  final String detail;
  final String? source;
  final String? timestamp;

  const ReasoningTraceStep({
    required this.step,
    required this.stage,
    required this.status,
    required this.detail,
    this.source,
    this.timestamp,
  });

  factory ReasoningTraceStep.fromJson(Map<String, dynamic> json) {
    return ReasoningTraceStep(
      step: (json['step'] is num) ? (json['step'] as num).toInt() : 0,
      stage: json['stage']?.toString() ?? '',
      status: json['status']?.toString() ?? '',
      detail: json['detail']?.toString() ?? '',
      source: json['source']?.toString(),
      timestamp: json['timestamp']?.toString(),
    );
  }
}

class FieldInquiry {
  final String id;
  final int fieldId;
  final String? fieldName;
  final String? cropName;
  final String? cropId;
  final String zoneId;
  final String? scanId;
  final String inquiryType;
  final String title;
  final String description;
  final String triggerReason;
  final String priority;
  final Map<String, dynamic> priorityExplanation;
  final String status;
  final double? latitude;
  final double? longitude;
  final double? locationAccuracy;
  final String? locationSource;
  final String? locationCapturedAt;
  final List<ReasoningTraceStep> reasoningTrace;
  final Map<String, dynamic>? reassessmentSummary;
  final bool isDemo;
  final bool hasLocation;
  final bool humanInspectionRequired;
  final String? assignedTo;
  final String createdAt;
  final String updatedAt;
  final String? resolvedAt;

  const FieldInquiry({
    required this.id,
    required this.fieldId,
    this.fieldName,
    this.cropName,
    this.cropId,
    required this.zoneId,
    this.scanId,
    required this.inquiryType,
    required this.title,
    required this.description,
    required this.triggerReason,
    required this.priority,
    this.priorityExplanation = const {},
    required this.status,
    this.latitude,
    this.longitude,
    this.locationAccuracy,
    this.locationSource,
    this.locationCapturedAt,
    this.reasoningTrace = const [],
    this.reassessmentSummary,
    this.isDemo = false,
    this.hasLocation = false,
    this.humanInspectionRequired = true,
    this.assignedTo,
    required this.createdAt,
    required this.updatedAt,
    this.resolvedAt,
  });

  factory FieldInquiry.fromJson(Map<String, dynamic> json) {
    final lat = (json['latitude'] is num) ? (json['latitude'] as num).toDouble() : null;
    final lon = (json['longitude'] is num) ? (json['longitude'] as num).toDouble() : null;
    final traceRaw = json['reasoning_trace'] as List? ?? const [];
    return FieldInquiry(
      id: json['id']?.toString() ?? '',
      fieldId: (json['field_id'] is num) ? (json['field_id'] as num).toInt() : 0,
      fieldName: json['field_name']?.toString(),
      cropName: json['crop_name']?.toString(),
      cropId: json['crop_id']?.toString(),
      zoneId: json['zone_id']?.toString() ?? '',
      scanId: json['scan_id']?.toString(),
      inquiryType: json['inquiry_type']?.toString() ?? '',
      title: json['title']?.toString() ?? '',
      description: json['description']?.toString() ?? '',
      triggerReason: json['trigger_reason']?.toString() ?? '',
      priority: json['priority']?.toString() ?? 'normal',
      priorityExplanation: Map<String, dynamic>.from(json['priority_explanation'] as Map? ?? const {}),
      status: json['status']?.toString() ?? 'pending',
      latitude: lat,
      longitude: lon,
      locationAccuracy: (json['location_accuracy'] is num) ? (json['location_accuracy'] as num).toDouble() : null,
      locationSource: json['location_source']?.toString(),
      locationCapturedAt: json['location_captured_at']?.toString(),
      reasoningTrace: traceRaw
          .whereType<Map>()
          .map((e) => ReasoningTraceStep.fromJson(Map<String, dynamic>.from(e)))
          .toList(),
      reassessmentSummary: json['reassessment_summary'] is Map
          ? Map<String, dynamic>.from(json['reassessment_summary'] as Map)
          : null,
      isDemo: json['is_demo'] == true,
      hasLocation: json['has_location'] == true || (lat != null && lon != null),
      humanInspectionRequired: json['human_inspection_required'] == true ||
          ['pending', 'assigned', 'in_progress', 'awaiting_verification'].contains(json['status']),
      assignedTo: json['assigned_to']?.toString(),
      createdAt: json['created_at']?.toString() ?? '',
      updatedAt: json['updated_at']?.toString() ?? '',
      resolvedAt: json['resolved_at']?.toString(),
    );
  }
}

class InquiryEvidence {
  final String id;
  final String evidenceType;
  final String metricName;
  final String? previousValue;
  final String? currentValue;
  final String? unit;
  final double? confidence;
  final String dataSource;
  final String? observedAt;
  final String evidenceSummary;
  final Map<String, dynamic> metadata;

  const InquiryEvidence({
    required this.id,
    required this.evidenceType,
    required this.metricName,
    this.previousValue,
    this.currentValue,
    this.unit,
    this.confidence,
    required this.dataSource,
    this.observedAt,
    required this.evidenceSummary,
    this.metadata = const {},
  });

  factory InquiryEvidence.fromJson(Map<String, dynamic> json) {
    return InquiryEvidence(
      id: json['id']?.toString() ?? '',
      evidenceType: json['evidence_type']?.toString() ?? '',
      metricName: json['metric_name']?.toString() ?? '',
      previousValue: json['previous_value']?.toString(),
      currentValue: json['current_value']?.toString(),
      unit: json['unit']?.toString(),
      confidence: (json['confidence'] is num) ? (json['confidence'] as num).toDouble() : null,
      dataSource: json['data_source']?.toString() ?? '',
      observedAt: json['observed_at']?.toString(),
      evidenceSummary: json['evidence_summary']?.toString() ?? '',
      metadata: Map<String, dynamic>.from(json['metadata'] as Map? ?? const {}),
    );
  }
}

class InquiryQuestion {
  final String id;
  final String questionKey;
  final String questionText;
  final int questionOrder;
  final String farmerExplanation;
  final Map<String, dynamic> operatorExplanation;
  final List<String> answerOptions;
  final String generationSource;
  final int questionVersion;

  const InquiryQuestion({
    required this.id,
    required this.questionKey,
    required this.questionText,
    required this.questionOrder,
    required this.farmerExplanation,
    this.operatorExplanation = const {},
    this.answerOptions = const ['Yes', 'No', 'Not sure', 'Not applicable'],
    this.generationSource = 'deterministic_rules',
    this.questionVersion = 1,
  });

  factory InquiryQuestion.fromJson(Map<String, dynamic> json) {
    final opts = (json['answer_options'] as List? ?? const ['Yes', 'No', 'Not sure', 'Not applicable'])
        .map((e) => e.toString())
        .toList();
    return InquiryQuestion(
      id: json['id']?.toString() ?? '',
      questionKey: json['question_key']?.toString() ?? '',
      questionText: json['question_text']?.toString() ?? '',
      questionOrder: (json['question_order'] is num) ? (json['question_order'] as num).toInt() : 0,
      farmerExplanation: json['farmer_explanation']?.toString() ?? '',
      operatorExplanation: Map<String, dynamic>.from(json['operator_explanation'] as Map? ?? const {}),
      answerOptions: opts,
      generationSource: json['generation_source']?.toString() ?? 'deterministic_rules',
      questionVersion: (json['question_version'] is num) ? (json['question_version'] as num).toInt() : 1,
    );
  }
}

class InquiryResponse {
  final String id;
  final String questionId;
  final String submittedBy;
  final String submittedByRole;
  final String selectedAnswer;
  final String? additionalNotes;
  final String submittedAt;
  final int version;

  const InquiryResponse({
    required this.id,
    required this.questionId,
    required this.submittedBy,
    required this.submittedByRole,
    required this.selectedAnswer,
    this.additionalNotes,
    required this.submittedAt,
    this.version = 1,
  });

  factory InquiryResponse.fromJson(Map<String, dynamic> json) {
    return InquiryResponse(
      id: json['id']?.toString() ?? '',
      questionId: json['question_id']?.toString() ?? '',
      submittedBy: json['submitted_by']?.toString() ?? '',
      submittedByRole: json['submitted_by_role']?.toString() ?? '',
      selectedAnswer: json['selected_answer']?.toString() ?? '',
      additionalNotes: json['additional_notes']?.toString(),
      submittedAt: json['submitted_at']?.toString() ?? '',
      version: (json['version'] is num) ? (json['version'] as num).toInt() : 1,
    );
  }
}

class InquiryResponseComparison {
  final String questionId;
  final String questionText;
  final InquiryResponse? farmerResponse;
  final InquiryResponse? operatorResponse;
  final bool hasConflict;

  const InquiryResponseComparison({
    required this.questionId,
    required this.questionText,
    this.farmerResponse,
    this.operatorResponse,
    this.hasConflict = false,
  });

  factory InquiryResponseComparison.fromJson(Map<String, dynamic> json) {
    return InquiryResponseComparison(
      questionId: json['question_id']?.toString() ?? '',
      questionText: json['question_text']?.toString() ?? '',
      farmerResponse: json['farmer_response'] is Map
          ? InquiryResponse.fromJson(Map<String, dynamic>.from(json['farmer_response'] as Map))
          : null,
      operatorResponse: json['operator_response'] is Map
          ? InquiryResponse.fromJson(Map<String, dynamic>.from(json['operator_response'] as Map))
          : null,
      hasConflict: json['has_conflict'] == true,
    );
  }
}

class InquiryAttachment {
  final String id;
  final String storagePath;
  final String fileType;
  final String? caption;
  final String createdAt;

  const InquiryAttachment({
    required this.id,
    required this.storagePath,
    required this.fileType,
    this.caption,
    required this.createdAt,
  });

  factory InquiryAttachment.fromJson(Map<String, dynamic> json) {
    return InquiryAttachment(
      id: json['id']?.toString() ?? '',
      storagePath: json['storage_path']?.toString() ?? '',
      fileType: json['file_type']?.toString() ?? 'image',
      caption: json['caption']?.toString(),
      createdAt: json['created_at']?.toString() ?? '',
    );
  }
}

class InquiryAuditEvent {
  final String id;
  final String actorRole;
  final String actionType;
  final String eventSource;
  final String? reason;
  final String createdAt;

  const InquiryAuditEvent({
    required this.id,
    required this.actorRole,
    required this.actionType,
    required this.eventSource,
    this.reason,
    required this.createdAt,
  });

  factory InquiryAuditEvent.fromJson(Map<String, dynamic> json) {
    return InquiryAuditEvent(
      id: json['id']?.toString() ?? '',
      actorRole: json['actor_role']?.toString() ?? '',
      actionType: json['action_type']?.toString() ?? '',
      eventSource: json['event_source']?.toString() ?? '',
      reason: json['reason']?.toString(),
      createdAt: json['created_at']?.toString() ?? '',
    );
  }
}

class InquiryDetail {
  final FieldInquiry inquiry;
  final List<InquiryEvidence> evidence;
  final List<InquiryQuestion> questions;
  final List<InquiryResponseComparison> comparisons;
  final List<InquiryAttachment> attachments;
  final List<InquiryAuditEvent> timeline;

  const InquiryDetail({
    required this.inquiry,
    required this.evidence,
    required this.questions,
    required this.comparisons,
    required this.attachments,
    required this.timeline,
  });

  factory InquiryDetail.fromJson(Map<String, dynamic> json) {
    return InquiryDetail(
      inquiry: FieldInquiry.fromJson(Map<String, dynamic>.from(json['inquiry'] as Map? ?? const {})),
      evidence: (json['evidence'] as List? ?? const [])
          .whereType<Map>()
          .map((e) => InquiryEvidence.fromJson(Map<String, dynamic>.from(e)))
          .toList(),
      questions: (json['questions'] as List? ?? const [])
          .whereType<Map>()
          .map((e) => InquiryQuestion.fromJson(Map<String, dynamic>.from(e)))
          .toList(),
      comparisons: (json['response_comparison'] as List? ?? const [])
          .whereType<Map>()
          .map((e) => InquiryResponseComparison.fromJson(Map<String, dynamic>.from(e)))
          .toList(),
      attachments: (json['attachments'] as List? ?? const [])
          .whereType<Map>()
          .map((e) => InquiryAttachment.fromJson(Map<String, dynamic>.from(e)))
          .toList(),
      timeline: (json['timeline'] as List? ?? const [])
          .whereType<Map>()
          .map((e) => InquiryAuditEvent.fromJson(Map<String, dynamic>.from(e)))
          .toList(),
    );
  }
}
