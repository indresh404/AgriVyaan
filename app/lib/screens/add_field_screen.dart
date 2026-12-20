import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/farm_field.dart';
import '../models/models.dart';
import '../services/agent_form_bridge.dart';
import '../services/api_service.dart';
import '../services/app_state.dart';
import '../services/field_storage_service.dart';
import '../utils/app_theme.dart';

const List<String> _cropOptions = [
  'Cotton',
  'Wheat',
  'Paddy',
  'Soybean',
  'Tomato',
  'Potato',
  'Maize',
  'Rice',
  'Sugarcane',
  'Other',
];

/// Form for adding or editing a field. Saves through [AppState] to the FastAPI
/// backend. When the voice agent emits `prefill_form` commands for the field
/// form, the controllers below are updated live.
class AddFieldScreen extends StatefulWidget {
  final List<FarmField> fields;
  final FieldStorageService? storageService; // legacy, unused
  final FarmField? existingField; // non-null = edit mode
  final String? defaultFid;
  final String? defaultUserName;

  const AddFieldScreen({
    super.key,
    this.fields = const [],
    this.storageService,
    this.existingField,
    this.defaultFid,
    this.defaultUserName,
  });

  @override
  State<AddFieldScreen> createState() => _AddFieldScreenState();
}

class _AddFieldScreenState extends State<AddFieldScreen> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _nameCtrl;
  late final TextEditingController _cropCtrl;
  late final TextEditingController _areaCtrl;
  late final TextEditingController _latitudeCtrl;
  late final TextEditingController _longitudeCtrl;

  String _selectedCrop = 'Cotton';
  bool _isCustomCrop = false;
  DateTime? _sowingDate;
  bool _isSaving = false;

  bool get _isEditMode => widget.existingField != null;

  @override
  void initState() {
    super.initState();
    final existing = widget.existingField;

    _nameCtrl = TextEditingController(text: existing?.name ?? '');
    final crop = existing?.crop ?? '';
    if (crop.isNotEmpty && _cropOptions.contains(crop) && crop != 'Other') {
      _selectedCrop = crop;
      _isCustomCrop = false;
    } else if (crop.isNotEmpty && crop != 'Not set') {
      _selectedCrop = 'Other';
      _isCustomCrop = true;
    } else {
      _selectedCrop = 'Cotton';
      _isCustomCrop = false;
    }
    _cropCtrl = TextEditingController(
      text: _isCustomCrop ? crop : (_selectedCrop == 'Other' ? '' : _selectedCrop),
    );

    _areaCtrl = TextEditingController(
      text: existing != null && existing.area > 0
          ? existing.area.toString()
          : '',
    );

    final hasCoords = existing != null &&
        existing.latitude != 0.0 &&
        existing.longitude != 0.0;
    _latitudeCtrl = TextEditingController(
      text: hasCoords ? existing.latitude.toString() : '',
    );
    _longitudeCtrl = TextEditingController(
      text: hasCoords ? existing.longitude.toString() : '',
    );

    _sowingDate = existing != null && existing.sowingDate.year > 2000
        ? existing.sowingDate
        : null;

    AgentFormBridge.instance.addListener(_onBridgeChanged);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _applyBridge(false);
    });
  }

  @override
  void dispose() {
    AgentFormBridge.instance.removeListener(_onBridgeChanged);
    _nameCtrl.dispose();
    _cropCtrl.dispose();
    _areaCtrl.dispose();
    _latitudeCtrl.dispose();
    _longitudeCtrl.dispose();
    super.dispose();
  }

  void _onBridgeChanged() {
    if (!mounted) return;
    _applyBridge(true);
  }

  void _applyBridge(bool notify) {
    final values = AgentFormBridge.instance.valuesFor('field');
    if (values.isEmpty) return;
    final name = values['name'];
    if (name != null && name.toString().isNotEmpty) _nameCtrl.text = name.toString();
    final area = values['area_ha'];
    if (area != null && area.toString().isNotEmpty) _areaCtrl.text = area.toString();
    final crop = values['crop_type'];
    if (crop != null && crop.toString().isNotEmpty) {
      final c = crop.toString();
      if (_cropOptions.contains(c) && c != 'Other') {
        _selectedCrop = c;
        _isCustomCrop = false;
        _cropCtrl.text = c;
      } else {
        _selectedCrop = 'Other';
        _isCustomCrop = true;
        _cropCtrl.text = c;
      }
    }
    if (notify && mounted) setState(() {});
  }

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _sowingDate ?? DateTime.now(),
      firstDate: DateTime(2000),
      lastDate: DateTime(2100),
    );
    if (picked != null) setState(() => _sowingDate = picked);
  }

  Future<void> _saveField() async {
    if (!_formKey.currentState!.validate()) return;

    final appState = AppStateProvider.of(context);
    setState(() => _isSaving = true);

    try {
      final fieldName = _nameCtrl.text.trim();
      final cropName = _isCustomCrop ? _cropCtrl.text.trim() : _selectedCrop;
      final areaVal = double.parse(_areaCtrl.text.trim());
      final latVal = _latitudeCtrl.text.trim().isEmpty
          ? 0.0
          : double.parse(_latitudeCtrl.text.trim());
      final lngVal = _longitudeCtrl.text.trim().isEmpty
          ? 0.0
          : double.parse(_longitudeCtrl.text.trim());
      final sowingIso = _sowingDate == null
          ? ''
          : DateFormat('yyyy-MM-dd').format(_sowingDate!);
      final locationStr = (latVal == 0.0 && lngVal == 0.0)
          ? 'Location not set'
          : 'Lat: ${latVal.toStringAsFixed(4)}, Long: ${lngVal.toStringAsFixed(4)}';

      final existing = widget.existingField;
      final cropField = CropField(
        id: existing?.id ?? '',
        name: fieldName,
        fieldNumber: existing?.fieldNumber ?? (widget.fields.length + 1),
        crop: cropName,
        area: areaVal,
        areaUnit: 'hectares',
        latitude: latVal,
        longitude: lngVal,
        sowingDate: sowingIso,
        cropStage: 'Not recorded',
        healthScore: 0,
        prevHealthScore: 0,
        lastScanDate: '',
        moistureStatus: 'UNKNOWN',
        zones: const [],
        sensors: const [],
        activeAlerts: const [],
        location: locationStr,
      );

      late CropField saved;
      if (_isEditMode) {
        saved = await appState.editField(cropField);
      } else {
        saved = await appState.addField(cropField);
      }

      AgentFormBridge.instance.clear('field');

      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              _isEditMode
                  ? 'Field "$fieldName" updated.'
                  : 'Field "${saved.name}" saved.',
            ),
            backgroundColor: AppTheme.primaryBlue,
          ),
        );
        Navigator.pop(context, saved);
      }
    } catch (e) {
      final msg = e is ApiException ? e.message : e.toString().replaceFirst('Exception: ', '');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Failed to save field: $msg'),
            backgroundColor: AppTheme.error,
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _isSaving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.scaffoldBackground,
      appBar: AppBar(
        title: Text(
          _isEditMode ? 'Edit Field' : 'Register New Field',
          style: const TextStyle(fontWeight: FontWeight.bold),
        ),
        elevation: 0.5,
      ),
      body: SafeArea(
        child: Form(
          key: _formKey,
          child: ListView(
            padding: const EdgeInsets.all(20),
            children: [
              _buildLabel('Field Name *'),
              TextFormField(
                controller: _nameCtrl,
                textCapitalization: TextCapitalization.words,
                decoration: const InputDecoration(
                  hintText: 'e.g. North Plot',
                  prefixIcon: Icon(Icons.landscape_outlined, color: AppTheme.textLight),
                ),
                validator: (v) =>
                    (v == null || v.trim().isEmpty) ? 'Enter field name' : null,
              ),
              const SizedBox(height: 16),

              _buildLabel('Crop'),
              DropdownButtonFormField<String>(
                initialValue: _selectedCrop,
                isExpanded: true,
                decoration: const InputDecoration(
                  prefixIcon: Icon(Icons.grass_outlined, color: AppTheme.textLight),
                  contentPadding: EdgeInsets.symmetric(horizontal: 12, vertical: 14),
                ),
                items: _cropOptions
                    .map((c) => DropdownMenuItem(value: c, child: Text(c)))
                    .toList(),
                onChanged: (v) {
                  if (v == null) return;
                  setState(() {
                    _selectedCrop = v;
                    _isCustomCrop = v == 'Other';
                    if (!_isCustomCrop) {
                      _cropCtrl.text = v;
                    } else {
                      _cropCtrl.clear();
                    }
                  });
                },
              ),
              if (_isCustomCrop) ...[
                const SizedBox(height: 10),
                TextFormField(
                  controller: _cropCtrl,
                  decoration: const InputDecoration(
                    hintText: 'Specify custom crop name',
                    prefixIcon: Icon(Icons.edit, color: AppTheme.textLight),
                  ),
                  validator: (v) {
                    if (_isCustomCrop && (v == null || v.trim().isEmpty)) {
                      return 'Please specify crop name';
                    }
                    return null;
                  },
                ),
              ],
              const SizedBox(height: 16),

              _buildLabel('Field Area (hectares) *'),
              TextFormField(
                controller: _areaCtrl,
                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                decoration: const InputDecoration(
                  hintText: 'e.g. 1.5',
                  prefixIcon: Icon(Icons.square_foot, color: AppTheme.textLight),
                  suffixText: 'ha',
                ),
                validator: (v) {
                  if (v == null || v.trim().isEmpty) {
                    return 'Please enter field area in hectares';
                  }
                  final num = double.tryParse(v.trim());
                  if (num == null || num <= 0) {
                    return 'Please enter a valid positive number';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 20),

              const Text(
                'Geographic Coordinates (optional)',
                style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: AppTheme.textPrimary,
                ),
              ),
              const SizedBox(height: 10),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: TextFormField(
                      controller: _latitudeCtrl,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                        signed: true,
                      ),
                      decoration: const InputDecoration(
                        labelText: 'Latitude',
                        hintText: 'e.g. 20.7453',
                      ),
                      validator: (v) {
                        if (v == null || v.trim().isEmpty) return null;
                        final num = double.tryParse(v.trim());
                        if (num == null || num < -90 || num > 90) {
                          return 'Valid: -90 to 90';
                        }
                        return null;
                      },
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: TextFormField(
                      controller: _longitudeCtrl,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                        signed: true,
                      ),
                      decoration: const InputDecoration(
                        labelText: 'Longitude',
                        hintText: 'e.g. 78.6022',
                      ),
                      validator: (v) {
                        if (v == null || v.trim().isEmpty) return null;
                        final num = double.tryParse(v.trim());
                        if (num == null || num < -180 || num > 180) {
                          return 'Valid: -180 to 180';
                        }
                        return null;
                      },
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 20),

              _buildLabel('Sowing Date (optional)'),
              InkWell(
                onTap: _pickDate,
                borderRadius: BorderRadius.circular(12),
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: AppTheme.border),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Row(
                    children: [
                      const Icon(
                        Icons.calendar_month_outlined,
                        color: AppTheme.primaryBlue,
                        size: 20,
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Text(
                          _sowingDate == null
                              ? 'Not set'
                              : DateFormat('MMMM d, y').format(_sowingDate!),
                          style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w500),
                        ),
                      ),
                      if (_sowingDate != null)
                        IconButton(
                          tooltip: 'Clear date',
                          icon: const Icon(Icons.close, size: 18),
                          onPressed: () => setState(() => _sowingDate = null),
                        )
                      else
                        const Icon(Icons.arrow_drop_down, color: AppTheme.textLight),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 28),

              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      style: OutlinedButton.styleFrom(
                        padding: const EdgeInsets.symmetric(vertical: 14),
                      ),
                      onPressed: _isSaving ? null : () => Navigator.pop(context),
                      child: const Text('Cancel'),
                    ),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    flex: 2,
                    child: ElevatedButton(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: AppTheme.primaryBlue,
                        foregroundColor: Colors.white,
                        padding: const EdgeInsets.symmetric(vertical: 14),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                      onPressed: _isSaving ? null : _saveField,
                      child: _isSaving
                          ? const Row(
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                SizedBox(
                                  width: 18,
                                  height: 18,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                    color: Colors.white,
                                  ),
                                ),
                                SizedBox(width: 10),
                                Text('Saving...', style: TextStyle(color: Colors.white)),
                              ],
                            )
                          : Text(
                              _isEditMode ? 'Save Changes' : 'Save Field',
                              style: const TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.bold,
                                color: Colors.white,
                              ),
                            ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 20),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildLabel(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Text(
        text,
        style: const TextStyle(
          fontSize: 13,
          fontWeight: FontWeight.w600,
          color: AppTheme.textPrimary,
        ),
      ),
    );
  }
}
