import 'package:flutter/material.dart';

import '../models/field_inquiry.dart';
import '../services/api_service.dart';
import 'field_inquiry_detail_screen.dart';

class FieldInquiriesScreen extends StatefulWidget {
  final int? fieldId;
  final String? fieldName;

  const FieldInquiriesScreen({
    super.key,
    this.fieldId,
    this.fieldName,
  });

  @override
  State<FieldInquiriesScreen> createState() => _FieldInquiriesScreenState();
}

class _FieldInquiriesScreenState extends State<FieldInquiriesScreen> {
  static const List<Map<String, String>> _filters = [
    {'key': 'all', 'label': 'All'},
    {'key': 'pending', 'label': 'Pending'},
    {'key': 'in_progress', 'label': 'Active'},
    {'key': 'awaiting_verification', 'label': 'Verify'},
    {'key': 'resolved', 'label': 'Done'},
  ];

  bool _loading = true;
  String? _error;
  String _selectedStatus = 'all';
  List<FieldInquiry> _inquiries = const [];
  InquirySummaryCounts _summary = const InquirySummaryCounts();

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      await ApiService.syncOfflineInquiryResponses();
      final res = await ApiService.getFieldInquiriesWithFallback(
        status: _selectedStatus == 'all' ? null : _selectedStatus,
        fieldId: widget.fieldId,
        fieldName: widget.fieldName,
      );
      final items = (res['items'] as List? ?? const [])
          .whereType<Map>()
          .map((e) => FieldInquiry.fromJson(Map<String, dynamic>.from(e)))
          .toList();
      final summary = InquirySummaryCounts.fromJson(
        Map<String, dynamic>.from(res['summary'] as Map? ?? const {}),
      );
      if (!mounted) return;
      setState(() {
        _inquiries = items;
        _summary = summary;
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

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF5F7F9),
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Field Inquiries', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
            if (widget.fieldName != null)
              Text(widget.fieldName!, style: const TextStyle(fontSize: 12, color: Colors.black54)),
          ],
        ),
        backgroundColor: Colors.white,
        foregroundColor: Colors.black87,
        elevation: 0,
        actions: [
          if (!_loading)
            Padding(
              padding: const EdgeInsets.only(right: 4),
              child: Center(
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                  decoration: BoxDecoration(
                    color: const Color(0xFFFFF7ED),
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: Colors.orange.shade200),
                  ),
                  child: Text(
                    '${_summary.total - _summary.resolved} Remaining',
                    style: TextStyle(
                      fontSize: 11.5,
                      fontWeight: FontWeight.w700,
                      color: Colors.orange.shade900,
                    ),
                  ),
                ),
              ),
            ),
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh),
            onPressed: _loading ? null : _load,
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            _buildSummaryRow(),
            const SizedBox(height: 12),
            _buildFilterChips(),
            const SizedBox(height: 14),
            if (_loading)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 48),
                child: Center(child: CircularProgressIndicator()),
              )
            else if (_error != null)
              _buildErrorCard()
            else if (_inquiries.isEmpty)
              _buildEmptyCard()
            else
              ..._inquiries.map(_buildInquiryCard),
          ],
        ),
      ),
    );
  }

  Widget _buildSummaryRow() {
    return Row(
      children: [
        _statBox('Total', _summary.total, Colors.blueGrey.shade700),
        const SizedBox(width: 8),
        _statBox('Pending', _summary.pending, Colors.orange.shade700),
        const SizedBox(width: 8),
        _statBox('High', _summary.highPriority, Colors.red.shade700),
        const SizedBox(width: 8),
        _statBox('Done', _summary.resolved, Colors.green.shade700),
      ],
    );
  }

  Widget _statBox(String label, int count, Color color) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 8),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: Colors.grey.shade200),
        ),
        child: Column(
          children: [
            Text('$count', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: color)),
            const SizedBox(height: 2),
            Text(label, style: TextStyle(fontSize: 11, color: Colors.grey.shade600, fontWeight: FontWeight.w600)),
          ],
        ),
      ),
    );
  }

  Widget _buildFilterChips() {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: _filters.map((f) {
          final key = f['key']!;
          final selected = _selectedStatus == key;
          return Padding(
            padding: const EdgeInsets.only(right: 8),
            child: ChoiceChip(
              label: Text(f['label']!),
              selected: selected,
              selectedColor: const Color(0xFFE8F5E9),
              onSelected: (_) {
                setState(() => _selectedStatus = key);
                _load();
              },
            ),
          );
        }).toList(),
      ),
    );
  }

  Widget _buildInquiryCard(FieldInquiry inq) {
    final priorityColor = _priorityColor(inq.priority);
    final statusColor = _statusColor(inq.status);

    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.grey.shade200),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: () async {
          await Navigator.of(context).push(
            MaterialPageRoute(
              builder: (_) => FieldInquiryDetailScreen(inquiryId: inq.id),
            ),
          );
          _load();
        },
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF1F5F9),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      'Zone ${inq.zoneId}',
                      style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12),
                    ),
                  ),
                  const SizedBox(width: 8),
                  _pill(inq.priority.toUpperCase(), priorityColor),
                  const Spacer(),
                  _pill(_shortStatus(inq.status), statusColor),
                ],
              ),
              const SizedBox(height: 10),
              Text(
                inq.title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
              ),
              const SizedBox(height: 4),
              Text(
                inq.triggerReason,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(fontSize: 13, color: Colors.grey.shade700, height: 1.3),
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  Icon(
                    inq.hasLocation ? Icons.location_on : Icons.location_off,
                    size: 14,
                    color: inq.hasLocation ? const Color(0xFF1B5E20) : Colors.grey,
                  ),
                  const SizedBox(width: 4),
                  Text(
                    inq.hasLocation ? 'GPS ready' : 'Zone only',
                    style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                  ),
                  const Spacer(),
                  Text(
                    _formatDate(inq.updatedAt),
                    style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                  ),
                  const SizedBox(width: 4),
                  Icon(Icons.chevron_right, size: 18, color: Colors.grey.shade400),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _pill(String text, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Text(
        text,
        style: TextStyle(color: color, fontSize: 10, fontWeight: FontWeight.w700),
      ),
    );
  }

  Widget _buildErrorCard() {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.red.shade50,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Column(
        children: [
          Text(_error ?? 'Could not load inquiries', textAlign: TextAlign.center),
          const SizedBox(height: 10),
          ElevatedButton(onPressed: _load, child: const Text('Retry')),
        ],
      ),
    );
  }

  Widget _buildEmptyCard() {
    return Container(
      padding: const EdgeInsets.all(28),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: Colors.grey.shade200),
      ),
      child: Column(
        children: [
          Icon(Icons.check_circle_outline, size: 40, color: Colors.green.shade600),
          const SizedBox(height: 8),
          const Text('No inquiries here', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
        ],
      ),
    );
  }

  String _shortStatus(String s) {
    switch (s) {
      case 'awaiting_verification':
        return 'VERIFY';
      case 'in_progress':
        return 'ACTIVE';
      default:
        return s.toUpperCase();
    }
  }

  Color _priorityColor(String p) {
    switch (p) {
      case 'critical':
        return Colors.red.shade800;
      case 'high':
        return Colors.deepOrange.shade700;
      case 'normal':
        return Colors.blue.shade700;
      default:
        return Colors.grey.shade700;
    }
  }

  Color _statusColor(String s) {
    switch (s) {
      case 'pending':
        return Colors.orange.shade800;
      case 'assigned':
      case 'in_progress':
        return Colors.indigo.shade700;
      case 'awaiting_verification':
        return Colors.purple.shade700;
      case 'verified':
      case 'resolved':
        return Colors.green.shade700;
      default:
        return Colors.grey.shade700;
    }
  }

  String _formatDate(String iso) {
    final dt = DateTime.tryParse(iso)?.toLocal();
    if (dt == null) return '';
    return '${dt.day.toString().padLeft(2, '0')}/${dt.month.toString().padLeft(2, '0')} '
        '${dt.hour.toString().padLeft(2, '0')}:${dt.minute.toString().padLeft(2, '0')}';
  }
}
