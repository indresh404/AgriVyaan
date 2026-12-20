import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/backend_models.dart';
import '../services/agent_form_bridge.dart';
import '../services/api_service.dart';
import '../services/app_state.dart';
import '../utils/app_theme.dart';

/// Create or edit a crop for a field. When the voice agent emits
/// `prefill_form` commands, the live controllers in this screen update as the
/// user answers questions.
class CropFormScreen extends StatefulWidget {
  final String? fieldId;
  final CropModel? existingCrop;

  const CropFormScreen({super.key, this.fieldId, this.existingCrop});

  @override
  State<CropFormScreen> createState() => _CropFormScreenState();
}

class _CropFormScreenState extends State<CropFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final _cropCtrl = TextEditingController();
  final _varietyCtrl = TextEditingController();
  final _sowingCtrl = TextEditingController();
  final _harvestCtrl = TextEditingController();
  final _notesCtrl = TextEditingController();

  String? _fieldId;
  String _growthStage = 'Germination';
  String _status = 'active';
  bool _saving = false;
  bool _bridgeAttached = false;

  static const _stages = [
    'Germination',
    'Vegetative',
    'Flowering',
    'Fruiting',
    'Maturity',
    'Harvested',
  ];
  static const _statuses = ['active', 'harvested', 'failed', 'archived'];

  bool get _isEdit => widget.existingCrop != null;

  @override
  void initState() {
    super.initState();
    final existing = widget.existingCrop;
    if (existing != null) {
      _fieldId = existing.fieldId.toString();
      _cropCtrl.text = existing.cropName;
      _varietyCtrl.text = existing.variety ?? '';
      _sowingCtrl.text = existing.sowingDate ?? '';
      _harvestCtrl.text = existing.expectedHarvestDate ?? '';
      _notesCtrl.text = existing.notes ?? '';
      _growthStage = _stages.contains(existing.growthStage)
          ? existing.growthStage
          : 'Germination';
      _status = _statuses.contains(existing.status) ? existing.status : 'active';
    } else if (widget.fieldId != null) {
      _fieldId = widget.fieldId;
    }

    AgentFormBridge.instance.addListener(_onBridgeChanged);
    _bridgeAttached = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _applyBridge(false);
      final appState = AppStateProvider.maybeOf(context);
      if (appState != null && appState.fields.isEmpty && !appState.isLoadingFields) {
        appState.refreshFields();
      }
    });
  }

  @override
  void dispose() {
    if (_bridgeAttached) {
      AgentFormBridge.instance.removeListener(_onBridgeChanged);
    }
    _cropCtrl.dispose();
    _varietyCtrl.dispose();
    _sowingCtrl.dispose();
    _harvestCtrl.dispose();
    _notesCtrl.dispose();
    super.dispose();
  }

  void _onBridgeChanged() {
    if (!mounted) return;
    _applyBridge(true);
  }

  void _applyBridge(bool notify) {
    final values = AgentFormBridge.instance.valuesFor('crop');
    if (values.isEmpty) return;
    void setIfChanged(TextEditingController c, dynamic v) {
      if (v == null) return;
      final s = v.toString();
      if (s.isNotEmpty && c.text != s) c.text = s;
    }

    if (values['field_id'] != null) {
      _fieldId = values['field_id'].toString();
    }
    setIfChanged(_cropCtrl, values['crop_name']);
    setIfChanged(_varietyCtrl, values['variety']);
    setIfChanged(_sowingCtrl, values['sowing_date']);
    setIfChanged(_harvestCtrl, values['expected_harvest_date']);
    if (notify && mounted) setState(() {});
  }

  Future<void> _pickDate(TextEditingController ctrl) async {
    DateTime initial = DateTime.tryParse(ctrl.text.trim()) ?? DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: initial,
      firstDate: DateTime(2000),
      lastDate: DateTime(2100),
    );
    if (picked != null) {
      ctrl.text = DateFormat('yyyy-MM-dd').format(picked);
    }
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    final appState = AppStateProvider.of(context);
    final fieldInt = int.tryParse(_fieldId ?? '');
    if (fieldInt == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Select a field first.')),
      );
      return;
    }
    setState(() => _saving = true);
    try {
      final crop = CropModel(
        id: _isEdit ? widget.existingCrop!.id : '',
        fieldId: fieldInt,
        cropName: _cropCtrl.text.trim(),
        variety: _varietyCtrl.text.trim().isEmpty ? null : _varietyCtrl.text.trim(),
        sowingDate: _sowingCtrl.text.trim().isEmpty ? null : _sowingCtrl.text.trim(),
        expectedHarvestDate:
            _harvestCtrl.text.trim().isEmpty ? null : _harvestCtrl.text.trim(),
        growthStage: _growthStage,
        status: _status,
        notes: _notesCtrl.text.trim().isEmpty ? null : _notesCtrl.text.trim(),
      );
      if (_isEdit) {
        await appState.updateCrop(
          widget.existingCrop!.id,
          crop.toCreatePayload()..remove('field_id'),
        );
      } else {
        await appState.addCrop(crop);
      }
      AgentFormBridge.instance.clear('crop');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(_isEdit ? 'Crop updated.' : 'Crop saved.'),
            backgroundColor: AppTheme.primaryBlue,
          ),
        );
        Navigator.of(context).pop(true);
      }
    } catch (e) {
      final msg = e is ApiException ? e.message : e.toString().replaceFirst('Exception: ', '');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not save crop: $msg'), backgroundColor: AppTheme.error),
        );
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    final fields = appState.fields;
    // Ensure a valid dropdown value when the selected field is a string id.
    final validField = fields.any((f) => f.id == _fieldId);
    final dropdownValue = validField ? _fieldId : null;

    return Scaffold(
      backgroundColor: AppTheme.scaffoldBackground,
      appBar: AppBar(
        title: Text(_isEdit ? 'Edit Crop' : 'Add Crop'),
        backgroundColor: Colors.white,
        foregroundColor: AppTheme.textPrimary,
      ),
      body: SafeArea(
        child: Form(
          key: _formKey,
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              if (fields.isEmpty)
                Container(
                  margin: const EdgeInsets.only(bottom: 12),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: AppTheme.warning.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: const Text(
                    'You have no fields yet. Add a field first from My Fields.',
                  ),
                ),
              DropdownButtonFormField<String>(
                initialValue: dropdownValue,
                isExpanded: true,
                decoration: const InputDecoration(
                  labelText: 'Field *',
                  prefixIcon: Icon(Icons.landscape_outlined),
                ),
                items: fields
                    .map(
                      (f) => DropdownMenuItem(
                        value: f.id,
                        child: Text('${f.name} (#${f.fieldNumber})'),
                      ),
                    )
                    .toList(),
                onChanged: (v) => setState(() => _fieldId = v),
                validator: (v) => v == null ? 'Select a field' : null,
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _cropCtrl,
                textCapitalization: TextCapitalization.words,
                decoration: const InputDecoration(
                  labelText: 'Crop name *',
                  hintText: 'e.g. Wheat, Cotton, Tomato',
                  prefixIcon: Icon(Icons.grass_outlined),
                ),
                validator: (v) =>
                    (v == null || v.trim().isEmpty) ? 'Enter crop name' : null,
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _varietyCtrl,
                decoration: const InputDecoration(
                  labelText: 'Variety (optional)',
                  prefixIcon: Icon(Icons.spa_outlined),
                ),
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _sowingCtrl,
                keyboardType: TextInputType.datetime,
                decoration: InputDecoration(
                  labelText: 'Sowing date (YYYY-MM-DD, optional)',
                  prefixIcon: const Icon(Icons.calendar_today_outlined),
                  suffixIcon: IconButton(
                    icon: const Icon(Icons.event),
                    onPressed: () => _pickDate(_sowingCtrl),
                  ),
                ),
                validator: (v) {
                  final s = v?.trim() ?? '';
                  if (s.isEmpty) return null;
                  return DateTime.tryParse(s) == null
                      ? 'Use format YYYY-MM-DD'
                      : null;
                },
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _harvestCtrl,
                keyboardType: TextInputType.datetime,
                decoration: InputDecoration(
                  labelText: 'Expected harvest date (optional)',
                  prefixIcon: const Icon(Icons.event_available_outlined),
                  suffixIcon: IconButton(
                    icon: const Icon(Icons.event),
                    onPressed: () => _pickDate(_harvestCtrl),
                  ),
                ),
                validator: (v) {
                  final s = v?.trim() ?? '';
                  if (s.isEmpty) return null;
                  if (DateTime.tryParse(s) == null) {
                    return 'Use format YYYY-MM-DD';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: DropdownButtonFormField<String>(
                      initialValue: _growthStage,
                      isExpanded: true,
                      decoration: const InputDecoration(labelText: 'Growth stage'),
                      items: _stages
                          .map((s) => DropdownMenuItem(value: s, child: Text(s)))
                          .toList(),
                      onChanged: (v) {
                        if (v != null) setState(() => _growthStage = v);
                      },
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: DropdownButtonFormField<String>(
                      initialValue: _status,
                      isExpanded: true,
                      decoration: const InputDecoration(labelText: 'Status'),
                      items: _statuses
                          .map((s) => DropdownMenuItem(value: s, child: Text(s)))
                          .toList(),
                      onChanged: (v) {
                        if (v != null) setState(() => _status = v);
                      },
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _notesCtrl,
                maxLines: 3,
                decoration: const InputDecoration(
                  labelText: 'Notes (optional)',
                  alignLabelWithHint: true,
                ),
              ),
              const SizedBox(height: 22),
              SizedBox(
                height: 52,
                child: ElevatedButton.icon(
                  onPressed: (_saving || fields.isEmpty) ? null : _save,
                  icon: _saving
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: Colors.white,
                          ),
                        )
                      : const Icon(Icons.save_outlined),
                  label: Text(_saving ? 'Saving...' : (_isEdit ? 'Save Changes' : 'Save Crop')),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
