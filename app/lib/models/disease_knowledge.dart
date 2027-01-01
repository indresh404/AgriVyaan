class DiseaseSource {
  final String organisation;
  final String sourceTitle;
  final String sourceUrl;
  final String reliabilityStatus;

  const DiseaseSource({
    required this.organisation,
    required this.sourceTitle,
    required this.sourceUrl,
    required this.reliabilityStatus,
  });

  factory DiseaseSource.fromJson(Map<String, dynamic> json) {
    return DiseaseSource(
      organisation: json['organisation']?.toString() ?? '',
      sourceTitle: json['source_title']?.toString() ?? '',
      sourceUrl: json['source_url']?.toString() ?? '',
      reliabilityStatus: json['reliability_status']?.toString() ?? 'source_reported',
    );
  }
}

class DiseaseKnowledge {
  final String id;
  final String cropName;
  final String diseaseName;
  final String slug;
  final String scientificName;
  final String shortDescription;
  final List<String> symptoms;
  final String favourableSummary;
  final String favourableDisclaimer;
  final List<String> prevention;
  final List<String> nonChemicalManagement;
  final String chemicalStatus;
  final String chemicalMessage;
  final String verificationStatus;
  final String? lastReviewedAt;
  final List<DiseaseSource> sources;

  const DiseaseKnowledge({
    required this.id,
    required this.cropName,
    required this.diseaseName,
    required this.slug,
    required this.scientificName,
    required this.shortDescription,
    required this.symptoms,
    required this.favourableSummary,
    required this.favourableDisclaimer,
    required this.prevention,
    required this.nonChemicalManagement,
    required this.chemicalStatus,
    required this.chemicalMessage,
    required this.verificationStatus,
    this.lastReviewedAt,
    required this.sources,
  });

  factory DiseaseKnowledge.fromJson(Map<String, dynamic> json) {
    List<String> strList(dynamic raw) {
      if (raw is! List) return const [];
      return raw
          .map((e) => e is Map ? (e['text']?.toString() ?? '') : e.toString())
          .where((s) => s.isNotEmpty)
          .toList();
    }

    final fav = json['favourable_conditions'] as Map? ?? const {};
    return DiseaseKnowledge(
      id: json['id']?.toString() ?? '',
      cropName: json['crop_name']?.toString() ?? 'Potato',
      diseaseName: json['disease_name']?.toString() ?? '',
      slug: json['slug']?.toString() ?? '',
      scientificName: json['scientific_name']?.toString() ?? '',
      shortDescription: json['short_description']?.toString() ?? '',
      symptoms: strList(json['symptoms']),
      favourableSummary: fav['weather_summary']?.toString() ?? '',
      favourableDisclaimer: fav['disclaimer']?.toString() ??
          'These conditions can favour disease development. They do not confirm that the disease is present.',
      prevention: strList(json['prevention']),
      nonChemicalManagement: strList(json['non_chemical_management']),
      chemicalStatus: json['chemical_guidance_status']?.toString() ?? 'unavailable',
      chemicalMessage: json['chemical_guidance_message']?.toString() ??
          'Chemical recommendations are currently unavailable. Please consult an authorised agricultural expert.',
      verificationStatus: json['verification_status']?.toString() ?? 'needs_review',
      lastReviewedAt: json['last_reviewed_at']?.toString(),
      sources: (json['sources'] as List? ?? const [])
          .whereType<Map>()
          .map((e) => DiseaseSource.fromJson(Map<String, dynamic>.from(e)))
          .toList(),
    );
  }
}
