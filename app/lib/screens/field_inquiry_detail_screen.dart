import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import 'package:url_launcher/url_launcher.dart';

import '../models/disease_knowledge.dart';
import '../models/field_explorer_models.dart';
import '../models/field_inquiry.dart';
import '../services/api_service.dart';
import '../services/app_state.dart';
import '../widgets/inquiry_voice_assistant.dart';
import 'field_navigation_screen.dart';

class FieldInquiryDetailScreen extends StatefulWidget {
  final String inquiryId;

  const FieldInquiryDetailScreen({super.key, required this.inquiryId});

  @override
  State<FieldInquiryDetailScreen> createState() => _FieldInquiryDetailScreenState();
}

class _FieldInquiryDetailScreenState extends State<FieldInquiryDetailScreen> {
  bool _loading = true;
  bool _submitting = false;
  String? _error;
  InquiryDetail? _detail;
  DiseaseKnowledge? _diseaseKb;
  double? _aiConfidence;

  final Map<String, String> _selectedAnswers = {};
  final Map<String, TextEditingController> _noteControllers = {};
  final Set<String> _expandedQuestions = {};
  final TextEditingController _reassessNotesController = TextEditingController();

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    for (final c in _noteControllers.values) {
      c.dispose();
    }
    _reassessNotesController.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final raw = await ApiService.getFieldInquiryDetailWithFallback(widget.inquiryId);
      final detail = InquiryDetail.fromJson(raw);
      if (!mounted) return;
      for (final q in detail.questions) {
        _noteControllers.putIfAbsent(q.id, () => TextEditingController());
      }
      DiseaseKnowledge? kb;
      double? aiConf;
      for (final ev in detail.evidence) {
        if (ev.evidenceType == 'ai_prediction' && ev.currentValue != null) {
          aiConf = ev.confidence;
          final rawKb = await ApiService.getDiseaseByLabelWithFallback(ev.currentValue!);
          if (rawKb != null) {
            kb = DiseaseKnowledge.fromJson(rawKb);
          }
          break;
        }
      }
      if (!mounted) return;
      setState(() {
        _detail = detail;
        _diseaseKb = kb;
        _aiConfidence = aiConf;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString();
        _loading = false;
      });
    }
  }

  Future<void> _submitResponses() async {
    final detail = _detail;
    if (detail == null) return;
    final payload = <Map<String, dynamic>>[];
    for (final q in detail.questions) {
      final ans = _selectedAnswers[q.id];
      if (ans != null) {
        payload.add({
          'question_id': q.id,
          'selected_answer': ans,
          'additional_notes': _noteControllers[q.id]?.text.trim(),
          if (detail.inquiry.latitude != null) 'inspection_latitude': detail.inquiry.latitude,
          if (detail.inquiry.longitude != null) 'inspection_longitude': detail.inquiry.longitude,
        });
      }
    }
    if (payload.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Select at least one answer')),
      );
      return;
    }

    setState(() => _submitting = true);
    try {
      final res = await ApiService.submitInquiryResponsesWithFallback(
        widget.inquiryId,
        payload,
        role: AppStateProvider.of(context).currentRole.toLowerCase(),
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(res['queued_offline'] == true ? 'Saved offline' : 'Submitted'),
        ),
      );
      await _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Failed: $e')));
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  Future<void> _uploadPhoto() async {
    final picked = await FilePicker.platform.pickFiles(type: FileType.image);
    final path = picked?.files.single.path;
    if (path == null) return;
    setState(() => _submitting = true);
    try {
      await ApiService.uploadInquiryAttachment(widget.inquiryId, File(path), caption: 'Inspection photo');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Photo added')));
      await _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Upload failed: $e')));
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  Future<void> _reassess() async {
    setState(() => _submitting = true);
    try {
      await ApiService.reassessInquiryWithFallback(
        widget.inquiryId,
        notes: _reassessNotesController.text.trim(),
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Updated')));
      await _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Failed: $e')));
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  Future<void> _changeStatus(String status) async {
    setState(() => _submitting = true);
    try {
      await ApiService.updateInquiryStatusWithFallback(widget.inquiryId, status);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Marked $status')));
      await _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Failed: $e')));
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final role = AppStateProvider.of(context).currentRole;
    final isOperator = role == 'OPERATOR' || role == 'ADMIN';

    return Scaffold(
      backgroundColor: const Color(0xFFF5F7F9),
      appBar: AppBar(
        title: Text(
          _detail != null ? 'Zone ${_detail!.inquiry.zoneId}' : 'Field Inquiry',
          style: const TextStyle(fontWeight: FontWeight.w700),
        ),
        backgroundColor: Colors.white,
        foregroundColor: Colors.black87,
        elevation: 0,
        actions: [
          if (_detail != null && _detail!.questions.isNotEmpty)
            IconButton(
              tooltip: 'Voice AI',
              icon: const Icon(Icons.mic, color: Color(0xFF1B5E20)),
              onPressed: () async {
                final saved = await InquiryVoiceAssistantSheet.show(context, _detail!);
                if (saved == true) _load();
              },
            ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null || _detail == null
              ? Center(child: Text(_error ?? 'Not found'))
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      _buildHeaderCard(_detail!.inquiry),
                      const SizedBox(height: 12),
                      if (isOperator) ...[
                        _buildOperatorPanel(_detail!),
                        const SizedBox(height: 12),
                      ],
                      _buildLocationCard(_detail!.inquiry, isOperator),
                      const SizedBox(height: 12),
                      if (_diseaseKb != null) ...[
                        _buildDiseaseKnowledgeCard(_diseaseKb!),
                        const SizedBox(height: 12),
                      ],
                      _buildChecklistCard(_detail!.questions, isOperator),
                      const SizedBox(height: 12),
                      _buildSecondaryAccordion(_detail!),
                    ],
                  ),
                ),
    );
  }

  Widget _card({required Widget child, Color? borderColor}) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: borderColor ?? Colors.grey.shade200),
      ),
      child: child,
    );
  }

  Widget _buildHeaderCard(FieldInquiry inq) {
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              _chip('Zone ${inq.zoneId}', const Color(0xFF1B5E20)),
              const SizedBox(width: 8),
              _chip(inq.priority.toUpperCase(), Colors.deepOrange.shade700),
              const Spacer(),
              _chip(inq.status.replaceAll('_', ' ').toUpperCase(), Colors.indigo.shade700),
            ],
          ),
          const SizedBox(height: 10),
          Text(inq.title, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800)),
          const SizedBox(height: 6),
          Text(
            inq.triggerReason,
            style: TextStyle(fontSize: 13.5, color: Colors.grey.shade800, height: 1.35),
          ),
          const SizedBox(height: 8),
          Text(
            '${inq.fieldName ?? 'Field ${inq.fieldId}'} • ${inq.cropName ?? 'Crop'}',
            style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
          ),
        ],
      ),
    );
  }

  Widget _buildOperatorPanel(InquiryDetail detail) {
    final inq = detail.inquiry;
    final conflicts = detail.comparisons.where((c) => c.hasConflict).toList();
    return _card(
      borderColor: Colors.indigo.shade200,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(Icons.engineering_outlined, size: 18, color: Colors.indigo.shade800),
              const SizedBox(width: 8),
              Text(
                'Operator Inspection Panel',
                style: TextStyle(fontWeight: FontWeight.w800, fontSize: 14, color: Colors.indigo.shade900),
              ),
              const Spacer(),
              if (conflicts.isNotEmpty)
                _chip('${conflicts.length} Conflict', Colors.amber.shade900),
            ],
          ),
          const Divider(height: 18),
          if (detail.evidence.isNotEmpty) ...[
            const Text('Technical Evidence', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12)),
            const SizedBox(height: 6),
            ...detail.evidence.map(
              (e) => Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('• ', style: TextStyle(fontWeight: FontWeight.bold)),
                    Expanded(
                      child: Text(
                        '${e.metricName}: ${e.currentValue ?? 'N/A'} (${e.dataSource})',
                        style: const TextStyle(fontSize: 12),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 10),
          ],
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              if (inq.status == 'pending' || inq.status == 'assigned')
                OutlinedButton(
                  onPressed: _submitting ? null : () => _changeStatus('in_progress'),
                  child: const Text('Start Inspection'),
                ),
              if (inq.status == 'in_progress' || inq.status == 'awaiting_verification')
                ElevatedButton(
                  onPressed: _submitting ? null : () => _changeStatus('verified'),
                  child: const Text('Verify'),
                ),
              if (inq.status == 'verified' || inq.status == 'awaiting_verification')
                OutlinedButton(
                  onPressed: _submitting ? null : () => _changeStatus('resolved'),
                  child: const Text('Resolve'),
                ),
              OutlinedButton.icon(
                onPressed: _submitting ? null : _uploadPhoto,
                icon: const Icon(Icons.add_a_photo_outlined, size: 16),
                label: const Text('Add Photo'),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _reassessNotesController,
                  decoration: const InputDecoration(
                    hintText: 'Operator note...',
                    isDense: true,
                    border: OutlineInputBorder(),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              ElevatedButton(
                onPressed: _submitting ? null : _reassess,
                child: const Text('Reassess'),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildDiseaseKnowledgeCard(DiseaseKnowledge kb) {
    final confStr = _aiConfidence != null ? '${(_aiConfidence! * 100).toStringAsFixed(0)}%' : 'Uncertain';
    return _card(
      borderColor: Colors.teal.shade200,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.menu_book_outlined, size: 18, color: Color(0xFF0F766E)),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Possible ${kb.diseaseName} (${kb.scientificName})',
                  style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 14),
                ),
              ),
              _chip('AI $confStr', Colors.teal.shade800),
            ],
          ),
          const SizedBox(height: 6),
          Text(kb.shortDescription, style: TextStyle(fontSize: 12.5, color: Colors.grey.shade700)),
          const SizedBox(height: 8),
          ExpansionTile(
            tilePadding: EdgeInsets.zero,
            title: const Text('Symptoms, Conditions & Management', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700)),
            children: [
              if (kb.symptoms.isNotEmpty) ...[
                const Align(alignment: Alignment.centerLeft, child: Text('Symptoms', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12))),
                ...kb.symptoms.map((s) => Align(alignment: Alignment.centerLeft, child: Text('• $s', style: const TextStyle(fontSize: 12)))),
                const SizedBox(height: 6),
              ],
              if (kb.favourableSummary.isNotEmpty) ...[
                const Align(alignment: Alignment.centerLeft, child: Text('Favourable Conditions', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12))),
                Align(alignment: Alignment.centerLeft, child: Text(kb.favourableSummary, style: const TextStyle(fontSize: 12))),
                Align(alignment: Alignment.centerLeft, child: Text(kb.favourableDisclaimer, style: TextStyle(fontSize: 11, color: Colors.grey.shade600))),
                const SizedBox(height: 6),
              ],
              if (kb.prevention.isNotEmpty) ...[
                const Align(alignment: Alignment.centerLeft, child: Text('Prevention & Non-Chemical Care', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12))),
                ...kb.prevention.map((p) => Align(alignment: Alignment.centerLeft, child: Text('• $p', style: const TextStyle(fontSize: 12)))),
                ...kb.nonChemicalManagement.map((m) => Align(alignment: Alignment.centerLeft, child: Text('• $m', style: const TextStyle(fontSize: 12)))),
                const SizedBox(height: 6),
              ],
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(color: Colors.amber.shade50, borderRadius: BorderRadius.circular(8)),
                child: Text(kb.chemicalMessage, style: TextStyle(fontSize: 11.5, color: Colors.amber.shade900, fontWeight: FontWeight.w600)),
              ),
              if (kb.sources.isNotEmpty) ...[
                const SizedBox(height: 6),
                Align(
                  alignment: Alignment.centerLeft,
                  child: TextButton.icon(
                    onPressed: () {
                      final uri = Uri.tryParse(kb.sources.first.sourceUrl);
                      if (uri != null) launchUrl(uri, mode: LaunchMode.externalApplication);
                    },
                    icon: const Icon(Icons.open_in_new, size: 14),
                    label: Text('Source: ${kb.sources.first.organisation}', style: const TextStyle(fontSize: 12)),
                  ),
                ),
              ],
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildLocationCard(FieldInquiry inq, bool isOperator) {
    final hasCoords = inq.latitude != null && inq.longitude != null;
    return _card(
      child: Row(
        children: [
          Icon(
            hasCoords ? Icons.location_on : Icons.location_off,
            color: hasCoords ? const Color(0xFF1B5E20) : Colors.orange.shade700,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Zone ${inq.zoneId}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                Text(
                  hasCoords
                      ? (isOperator
                          ? '${inq.latitude!.toStringAsFixed(4)}, ${inq.longitude!.toStringAsFixed(4)} (±${inq.locationAccuracy?.toStringAsFixed(0) ?? '?'}m)'
                          : 'GPS location ready')
                      : 'Check Zone ${inq.zoneId} on map',
                  style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                ),
              ],
            ),
          ),
          if (hasCoords)
            FilledButton.tonalIcon(
              onPressed: () {
                Navigator.of(context).push(
                  MaterialPageRoute(
                    builder: (_) => FieldNavigationScreen(
                      targetName: 'Zone ${inq.zoneId}',
                      target: ExplorerLatLng(inq.latitude!, inq.longitude!),
                      isArea: true,
                      actionCategory: inq.inquiryType.contains('growth') ? 'water' : 'pest',
                      arrivalAction: inq.inquiryType.contains('growth')
                          ? 'Check water & soil moisture, then inspect leaves.'
                          : 'Check for pests, leaf spots, or water stress.',
                    ),
                  ),
                );
              },
              icon: const Icon(Icons.navigation_outlined, size: 16),
              label: const Text('Navigate'),
            ),
        ],
      ),
    );
  }

  Widget _buildChecklistCard(List<InquiryQuestion> questions, bool isOperator) {
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Text('Field Checklist', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 15)),
              const Spacer(),
              TextButton.icon(
                onPressed: () async {
                  if (_detail == null) return;
                  final saved = await InquiryVoiceAssistantSheet.show(context, _detail!);
                  if (saved == true) _load();
                },
                icon: const Icon(Icons.mic, size: 16),
                label: const Text('Voice AI'),
              ),
            ],
          ),
          const SizedBox(height: 6),
          ...questions.map((q) {
            final expanded = _expandedQuestions.contains(q.id);
            final evList = q.operatorExplanation['evidence_values'] as List? ?? const [];
            return Container(
              margin: const EdgeInsets.only(bottom: 10),
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: const Color(0xFFF8FAFC),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: Colors.grey.shade200),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          '${q.questionOrder}. ${q.questionText}',
                          style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5),
                        ),
                      ),
                      IconButton(
                        tooltip: 'Why?',
                        icon: Icon(expanded ? Icons.expand_less : Icons.help_outline, size: 18),
                        onPressed: () {
                          setState(() {
                            if (expanded) {
                              _expandedQuestions.remove(q.id);
                            } else {
                              _expandedQuestions.add(q.id);
                            }
                          });
                        },
                      ),
                    ],
                  ),
                  Wrap(
                    spacing: 6,
                    children: q.answerOptions.map((opt) {
                      return ChoiceChip(
                        label: Text(opt, style: const TextStyle(fontSize: 12)),
                        selected: _selectedAnswers[q.id] == opt,
                        onSelected: (_) => setState(() => _selectedAnswers[q.id] = opt),
                      );
                    }).toList(),
                  ),
                  if (expanded) ...[
                    const SizedBox(height: 6),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(color: Colors.green.shade100),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(q.farmerExplanation, style: const TextStyle(fontSize: 12)),
                          if (isOperator && evList.isNotEmpty) ...[
                            const Divider(height: 12),
                            ...evList.whereType<Map>().map(
                                  (ev) => Text(
                                    '${ev['label']}: ${ev['value']} (${ev['source']})',
                                    style: TextStyle(fontSize: 11, color: Colors.indigo.shade800),
                                  ),
                                ),
                          ],
                        ],
                      ),
                    ),
                  ],
                ],
              ),
            );
          }),
          const SizedBox(height: 4),
          SizedBox(
            width: double.infinity,
            child: FilledButton(
              onPressed: _submitting ? null : _submitResponses,
              style: FilledButton.styleFrom(backgroundColor: const Color(0xFF1B5E20)),
              child: const Text('Submit Answers'),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSecondaryAccordion(InquiryDetail detail) {
    final inq = detail.inquiry;
    return _card(
      child: Column(
        children: [
          ExpansionTile(
            tilePadding: EdgeInsets.zero,
            title: const Text('Responses & Conflicts', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
            children: detail.comparisons.map((c) {
              return ListTile(
                dense: true,
                contentPadding: EdgeInsets.zero,
                title: Text(c.questionText, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                subtitle: Text(
                  'Farmer: ${c.farmerResponse?.selectedAnswer ?? '-'}  |  Operator: ${c.operatorResponse?.selectedAnswer ?? '-'}',
                  style: TextStyle(
                    fontSize: 12,
                    color: c.hasConflict ? Colors.amber.shade900 : Colors.grey.shade700,
                  ),
                ),
                trailing: c.hasConflict ? const Icon(Icons.warning_amber, color: Colors.amber, size: 18) : null,
              );
            }).toList(),
          ),
          if (inq.reasoningTrace.isNotEmpty)
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: const Text('AI Reasoning Steps', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
              children: inq.reasoningTrace
                  .map(
                    (s) => ListTile(
                      dense: true,
                      contentPadding: EdgeInsets.zero,
                      leading: CircleAvatar(radius: 11, child: Text('${s.step}', style: const TextStyle(fontSize: 10))),
                      title: Text(s.stage, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                      subtitle: Text(s.detail, style: const TextStyle(fontSize: 11.5)),
                    ),
                  )
                  .toList(),
            ),
          if (inq.reassessmentSummary != null)
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: const Text('Reassessment Summary', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
              children: [
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Text(
                    '${inq.reassessmentSummary!['updated_explanation'] ?? ''}\n'
                    'Next: ${inq.reassessmentSummary!['recommended_next_step'] ?? ''}',
                    style: const TextStyle(fontSize: 12),
                  ),
                ),
              ],
            ),
          ExpansionTile(
            tilePadding: EdgeInsets.zero,
            title: Text('History (${detail.timeline.length})', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
            children: detail.timeline
                .map(
                  (ev) => ListTile(
                    dense: true,
                    contentPadding: EdgeInsets.zero,
                    leading: const Icon(Icons.circle, size: 8, color: Color(0xFF1B5E20)),
                    title: Text(ev.actionType.replaceAll('_', ' '), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                    subtitle: Text(ev.reason ?? ev.eventSource, style: const TextStyle(fontSize: 11)),
                  ),
                )
                .toList(),
          ),
        ],
      ),
    );
  }

  Widget _chip(String text, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Text(text, style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: color)),
    );
  }
}
