import 'dart:async';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/models.dart';
import '../services/app_shell_controller.dart';
import '../services/app_state.dart';
import '../utils/app_theme.dart';
import 'soil_health_card_upload_screen.dart';
import '../widgets/ai_highlight_anchor.dart';

class _CropOption {
  final String name;
  final IconData icon;
  const _CropOption(this.name, this.icon);
}

const List<_CropOption> _cropOptions = [
  _CropOption('Potato', Icons.grain_rounded),
  _CropOption('Cotton', Icons.grass_rounded),
  _CropOption('Wheat', Icons.agriculture_rounded),
  _CropOption('Paddy', Icons.rice_bowl_rounded),
  _CropOption('Soybean', Icons.spa_rounded),
  _CropOption('Tomato', Icons.local_florist_rounded),
  _CropOption('Maize', Icons.grass_rounded),
  _CropOption('Sugarcane', Icons.park_rounded),
  _CropOption('Other', Icons.more_horiz_rounded),
];

/// "Add Crop" tab: only the crop-adding form, nothing else.
class AddCropScreen extends StatefulWidget {
  const AddCropScreen({super.key});

  @override
  State<AddCropScreen> createState() => _AddCropScreenState();
}

class _AddCropScreenState extends State<AddCropScreen> {
  final _formKey = GlobalKey<FormState>();
  bool _showAddForm = false;
  final _nameCtrl = TextEditingController();
  final _areaCtrl = TextEditingController();
  final _customCropCtrl = TextEditingController();

  String _crop = 'Potato';
  bool _isCustomCrop = false;
  String _areaUnit = 'acres';
  DateTime? _sowingDate;
  bool _saving = false;
  String? _error;
  String? _soilCardPath;
  String? _soilCardName;
  bool _soilCardIsPdf = false;

  @override
  void dispose() {
    _nameCtrl.dispose();
    _areaCtrl.dispose();
    _customCropCtrl.dispose();
    super.dispose();
  }

  Future<void> _pickSowingDate() async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _sowingDate ?? now,
      firstDate: DateTime(2020),
      lastDate: now,
      builder: (context, child) => Theme(
        data: Theme.of(context).copyWith(
          colorScheme: ColorScheme.fromSeed(
            seedColor: AppTheme.primaryBlue,
            primary: AppTheme.primaryBlue,
          ),
        ),
        child: child!,
      ),
    );
    if (picked != null) setState(() => _sowingDate = picked);
  }

  Future<void> _pickSoilCard({required bool isPdf}) async {
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: isPdf
            ? const ['pdf']
            : const ['jpg', 'jpeg', 'png', 'webp'],
        withData: false,
      );
      if (result == null || result.files.isEmpty) return;
      final file = result.files.first;
      if (file.path == null || file.path!.trim().isEmpty) {
        throw const FormatException('Could not open the selected document.');
      }
      if (!mounted) return;
      setState(() {
        _soilCardPath = file.path;
        _soilCardName = file.name;
        _soilCardIsPdf = isPdf;
      });
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Could not select Soil Health Card: $e'),
            backgroundColor: AppTheme.error,
          ),
        );
      }
    }
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final appState = AppStateProvider.of(context);
      final enteredArea = double.parse(_areaCtrl.text.trim());
      // The backend stores area_ha. Convert acres to hectares.
      final areaHa = _areaUnit == 'acres'
          ? enteredArea * 0.404686
          : enteredArea;
      final cropName = _isCustomCrop ? _customCropCtrl.text.trim() : _crop;
      final plotName = _nameCtrl.text.trim();

      final savedField = await appState.addField(
        CropField(
          id: '',
          name: plotName,
          crop: cropName,
          area: areaHa,
          areaUnit: 'hectares',
          sowingDate: _sowingDate == null
              ? ''
              : DateFormat('yyyy-MM-dd').format(_sowingDate!),
          cropStage: 'Not recorded',
          healthScore: 0,
          prevHealthScore: 0,
          lastScanDate: '',
          moistureStatus: 'UNKNOWN',
          zones: const [],
          sensors: const [],
          activeAlerts: const [],
          location: null,
        ),
      );

      final soilPath = _soilCardPath;
      final soilName = _soilCardName;
      final soilIsPdf = _soilCardIsPdf;

      if (!mounted) return;
      _formKey.currentState!.reset();
      setState(() {
        _nameCtrl.clear();
        _areaCtrl.clear();
        _customCropCtrl.clear();
        _crop = 'Potato';
        _isCustomCrop = false;
        _areaUnit = 'acres';
        _sowingDate = null;
        _soilCardPath = null;
        _soilCardName = null;
        _soilCardIsPdf = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Crop "$plotName" added successfully.'),
          backgroundColor: AppTheme.primaryBlue,
        ),
      );
      if (soilPath != null) {
        unawaited(
          Navigator.of(context).push(
            MaterialPageRoute(
              builder: (_) => SoilHealthCardUploadScreen(
                fieldId: savedField.id,
                fieldName: savedField.name,
                initialFilePath: soilPath,
                initialFileName: soilName,
                initialIsPdf: soilIsPdf,
              ),
            ),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        setState(() => _error = 'Could not save the crop: $e');
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final acreHint = double.tryParse(_areaCtrl.text.trim()) ?? 0;
    final appState = AppStateProvider.of(context);
    final existingFields = appState.fields;

    return Scaffold(
      backgroundColor: const Color(0xFFF5F8FF),
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF0B1F3A),
        elevation: 0,
        title: const Text(
          'Add Crop',
          style: TextStyle(fontWeight: FontWeight.w800),
        ),
      ),
      body: SafeArea(
        bottom: false,
        child: Form(
          key: _formKey,
          child: ListView(
            padding: EdgeInsets.fromLTRB(
              16,
              14,
              16,
              120 + MediaQuery.paddingOf(context).bottom,
            ),
            children: [
              if (existingFields.isNotEmpty) ...[
                _card(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Existing Crops',
                        style: TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w800,
                          color: Color(0xFF0B1F3A),
                        ),
                      ),
                      const SizedBox(height: 10),
                      ...existingFields.map(
                        (f) => ListTile(
                          contentPadding: EdgeInsets.zero,
                          dense: true,
                          leading: CircleAvatar(
                            radius: 18,
                            backgroundColor: const Color(0xFFEAF2FF),
                            child: const Icon(
                              Icons.eco_rounded,
                              color: Color(0xFF0A66FF),
                              size: 18,
                            ),
                          ),
                          title: Text(
                            f.crop.isNotEmpty ? '${f.crop} • ${f.name}' : f.name,
                            style: const TextStyle(
                              fontWeight: FontWeight.w700,
                              color: Color(0xFF0B1F3A),
                            ),
                          ),
                          subtitle: Text(
                            '${f.area.toStringAsFixed(2)} ${f.areaUnit}',
                            style: const TextStyle(
                              fontSize: 12,
                              color: Color(0xFF5B6B82),
                            ),
                          ),
                          trailing: const Icon(
                            Icons.chevron_right_rounded,
                            color: Color(0xFF64748B),
                          ),
                          onTap: () => AppShellController.tabIndex.value = 2,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  child: ElevatedButton.icon(
                    onPressed: () {
                      setState(() => _showAddForm = !_showAddForm);
                    },
                    icon: Icon(_showAddForm
                        ? Icons.expand_less_rounded
                        : Icons.add_circle_outline_rounded),
                    label: Text(
                        _showAddForm ? 'Hide New Crop Form' : 'Add New Crop'),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF0A66FF),
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(vertical: 14),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(14),
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 16),
              ],
              if (_showAddForm || existingFields.isEmpty) ...[
              const Text(
                'Enter crop details. It will appear in the Crop tab.',
                style: TextStyle(
                  fontSize: 13,
                  color: Color(0xFF5B6B82),
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 18),
              AiHighlightAnchor(
                targetKey: 'add_crop_form',
                child: _card(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _label('Choose crop *'),
                      const SizedBox(height: 8),
                      Wrap(
                        spacing: 8,
                        runSpacing: 8,
                        children: _cropOptions.map((option) {
                          final selected =
                              !_isCustomCrop && _crop == option.name;
                          return ChoiceChip(
                            avatar: Icon(
                              option.icon,
                              size: 18,
                              color: selected
                                  ? Colors.white
                                  : const Color(0xFF0A66FF),
                            ),
                            label: Text(option.name),
                            selected: selected,
                            selectedColor: const Color(0xFF0A66FF),
                            labelStyle: TextStyle(
                              color: selected
                                  ? Colors.white
                                  : const Color(0xFF0B1F3A),
                              fontWeight: FontWeight.w600,
                            ),
                            onSelected: (_) {
                              setState(() {
                                _crop = option.name;
                                _isCustomCrop = option.name == 'Other';
                                if (!_isCustomCrop) _customCropCtrl.clear();
                              });
                            },
                          );
                        }).toList(),
                      ),
                      if (_isCustomCrop) ...[
                        const SizedBox(height: 12),
                        TextFormField(
                          controller: _customCropCtrl,
                          textCapitalization: TextCapitalization.words,
                          decoration: const InputDecoration(
                            labelText: 'Crop name *',
                            hintText: 'e.g. Onion',
                            prefixIcon: Icon(Icons.edit_outlined),
                          ),
                          validator: (v) {
                            if (_isCustomCrop &&
                                (v == null || v.trim().isEmpty)) {
                              return 'Enter the crop name';
                            }
                            return null;
                          },
                        ),
                      ],
                      const SizedBox(height: 18),
                      _label('Plot name *'),
                      const SizedBox(height: 8),
                      TextFormField(
                        controller: _nameCtrl,
                        textCapitalization: TextCapitalization.words,
                        decoration: const InputDecoration(
                          hintText: 'e.g. North plot',
                          prefixIcon: Icon(Icons.landscape_outlined),
                        ),
                        validator: (v) {
                          if (v == null || v.trim().isEmpty) {
                            return 'Enter a crop name';
                          }
                          return null;
                        },
                      ),
                      const SizedBox(height: 18),
                      _label('Area *'),
                      const SizedBox(height: 8),
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(
                            flex: 3,
                            child: TextFormField(
                              controller: _areaCtrl,
                              keyboardType:
                                  const TextInputType.numberWithOptions(
                                    decimal: true,
                                  ),
                              onChanged: (_) => setState(() {}),
                              decoration: const InputDecoration(
                                hintText: 'e.g. 2.5',
                                prefixIcon: Icon(Icons.square_foot),
                              ),
                              validator: (v) {
                                final value = double.tryParse(v?.trim() ?? '');
                                if (value == null || value <= 0) {
                                  return 'Enter valid area';
                                }
                                if (value > 10000) {
                                  return 'Area is too large';
                                }
                                return null;
                              },
                            ),
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            flex: 2,
                            child: DropdownButtonFormField<String>(
                              value: _areaUnit,
                              decoration: const InputDecoration(),
                              items: const [
                                DropdownMenuItem(
                                  value: 'acres',
                                  child: Text('Acres'),
                                ),
                                DropdownMenuItem(
                                  value: 'hectares',
                                  child: Text('Hectares'),
                                ),
                              ],
                              onChanged: (v) {
                                if (v != null) setState(() => _areaUnit = v);
                              },
                            ),
                          ),
                        ],
                      ),
                      if (acreHint > 0) ...[
                        const SizedBox(height: 6),
                        Text(
                          _areaUnit == 'acres'
                              ? '= ${(acreHint * 0.404686).toStringAsFixed(2)} hectares'
                              : '= ${(acreHint / 0.404686).toStringAsFixed(2)} acres',
                          style: const TextStyle(
                            fontSize: 12,
                            color: Color(0xFF5B6B82),
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ],
                      const SizedBox(height: 18),
                      _label('Sowing date (optional)'),
                      const SizedBox(height: 8),
                      InkWell(
                        borderRadius: BorderRadius.circular(12),
                        onTap: _pickSowingDate,
                        child: InputDecorator(
                          decoration: const InputDecoration(
                            prefixIcon: Icon(Icons.calendar_today_outlined),
                            suffixIcon: Icon(Icons.keyboard_arrow_down_rounded),
                          ),
                          child: Text(
                            _sowingDate == null
                                ? 'Not sown yet / choose date'
                                : DateFormat('d MMM yyyy').format(_sowingDate!),
                            style: TextStyle(
                              color: _sowingDate == null
                                  ? AppTheme.textLight
                                  : AppTheme.textPrimary,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ),
                      ),
                      if (_sowingDate != null)
                        Align(
                          alignment: Alignment.centerRight,
                          child: TextButton(
                            onPressed: () => setState(() => _sowingDate = null),
                            child: const Text('Clear date'),
                          ),
                        ),
                      const SizedBox(height: 18),
                      _label('Soil Health Card (optional)'),
                      const SizedBox(height: 6),
                      const Text(
                        'Attach a soil report image or PDF with this crop. After saving the crop, it opens for review and verification.',
                        style: TextStyle(
                          fontSize: 12,
                          color: Color(0xFF5B6B82),
                          fontWeight: FontWeight.w500,
                          height: 1.35,
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Expanded(
                            child: OutlinedButton.icon(
                              onPressed: _saving
                                  ? null
                                  : () => _pickSoilCard(isPdf: true),
                              icon: const Icon(Icons.picture_as_pdf_rounded),
                              label: const Text('Upload PDF'),
                              style: OutlinedButton.styleFrom(
                                foregroundColor: const Color(0xFF0A66FF),
                                side: const BorderSide(
                                  color: Color(0xFFBFD5FF),
                                ),
                                padding: const EdgeInsets.symmetric(
                                  vertical: 12,
                                ),
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                            ),
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: OutlinedButton.icon(
                              onPressed: _saving
                                  ? null
                                  : () => _pickSoilCard(isPdf: false),
                              icon: const Icon(Icons.image_outlined),
                              label: const Text('Upload Image'),
                              style: OutlinedButton.styleFrom(
                                foregroundColor: const Color(0xFF0A66FF),
                                side: const BorderSide(
                                  color: Color(0xFFBFD5FF),
                                ),
                                padding: const EdgeInsets.symmetric(
                                  vertical: 12,
                                ),
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                      if (_soilCardPath != null) ...[
                        const SizedBox(height: 10),
                        Container(
                          padding: const EdgeInsets.fromLTRB(12, 8, 4, 8),
                          decoration: BoxDecoration(
                            color: const Color(0xFFF2F7FF),
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: const Color(0xFFBFD5FF)),
                          ),
                          child: Row(
                            children: [
                              Icon(
                                _soilCardIsPdf
                                    ? Icons.picture_as_pdf_rounded
                                    : Icons.image_outlined,
                                color: const Color(0xFF0A66FF),
                                size: 20,
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  _soilCardName ?? 'Soil Health Card',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(
                                    fontSize: 12.5,
                                    fontWeight: FontWeight.w700,
                                    color: Color(0xFF0B1F3A),
                                  ),
                                ),
                              ),
                              IconButton(
                                tooltip: 'Remove attachment',
                                onPressed: _saving
                                    ? null
                                    : () => setState(() {
                                        _soilCardPath = null;
                                        _soilCardName = null;
                                        _soilCardIsPdf = false;
                                      }),
                                icon: const Icon(
                                  Icons.close_rounded,
                                  size: 18,
                                  color: Color(0xFF5B6B82),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                      if (_error != null) ...[
                        const SizedBox(height: 10),
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Icon(
                              Icons.error_outline_rounded,
                              size: 18,
                              color: AppTheme.error,
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                _error!,
                                style: const TextStyle(
                                  color: AppTheme.error,
                                  fontSize: 12,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ],
                      const SizedBox(height: 20),
                      FilledButton.icon(
                        onPressed: _saving ? null : _save,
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
                        label: Text(_saving ? 'Savingâ€¦' : 'Save crop'),
                        style: FilledButton.styleFrom(
                          minimumSize: const Size.fromHeight(50),
                          backgroundColor: const Color(0xFF0A66FF),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _label(String text) => Text(
    text,
    style: const TextStyle(
      fontSize: 13,
      fontWeight: FontWeight.w800,
      color: Color(0xFF0B1F3A),
    ),
  );

  Widget _card({required Widget child}) => Container(
    padding: const EdgeInsets.all(16),
    decoration: BoxDecoration(
      color: Colors.white,
      borderRadius: BorderRadius.circular(18),
      border: Border.all(color: const Color(0xFFDBE7F8)),
    ),
    child: child,
  );
}
