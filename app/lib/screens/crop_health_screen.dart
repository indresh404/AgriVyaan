import 'dart:async';
import 'dart:io';

import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:path_provider/path_provider.dart';
import 'package:pdf/pdf.dart';
import 'package:pdf/widgets.dart' as pw;
import 'package:share_plus/share_plus.dart';

import '../models/backend_models.dart';
import '../models/models.dart';
import '../services/app_shell_controller.dart';
import '../services/api_service.dart';
import '../services/app_state.dart';
import '../services/sarvam_service.dart';
import '../widgets/crop_field_map.dart';
import 'stores_screen.dart';
import '../widgets/ai_highlight_anchor.dart';

class CropHealthScreen extends StatefulWidget {
  const CropHealthScreen({super.key});

  @override
  State<CropHealthScreen> createState() => _CropHealthScreenState();
}

class _CropHealthScreenState extends State<CropHealthScreen> {
  String? _selectedFieldId;
  bool _requestedInitialLoad = false;
  String _soilCondition = 'Slight Wet Soil';
  bool _speaking = false;
  String _aiVoiceState = 'idle'; // idle | thinking | speaking | paused | error
  String _explanationText = '';
  String? _aiVoiceError;
  final AudioPlayer _player = AudioPlayer();
  final SarvamService _sarvam = SarvamService();
  static const MethodChannel _screenChannel =
      MethodChannel('com.example.app/screen');

  @override
  void initState() {
    super.initState();
    AppShellController.pendingAutoExplainTab.addListener(_onPendingAutoExplain);
  }

  void _onPendingAutoExplain() {
    if (!mounted) return;
    if (AppShellController.pendingAutoExplainTab.value != 2) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _maybeAutoExplain(AppStateProvider.of(context));
    });
  }

  Future<void> _maybeAutoExplain(AppState appState) async {
    if (!mounted) return;
    if (AppShellController.pendingAutoExplainTab.value != 2) return;
    if (appState.isLoadingFields || appState.isLoadingCrops) {
      debugPrint('[NAV] Waiting for Crop Health data to finish loading...');
      return;
    }
    final consumed = AppShellController.consumePostNavExplain(2);
    if (consumed == null) return;
    debugPrint('[NAV] Destination ready (Crop Health)');
    final fields = appState.fields;
    if (fields.isEmpty) {
      debugPrint('[NAV] Data unavailable (no fields added yet)');
      await _speakPlainText(
        'Crop Health is open. No field is added yet. Use the Add Crop tab to add your first crop.',
        appState.currentLanguage,
      );
      return;
    }
    final selected = fields.firstWhere(
      (f) => f.id == _selectedFieldId,
      orElse: () => fields.first,
    );
    debugPrint('[NAV] Data ready (field=${selected.name}) -> Speech requested');
    await _explainByVoice(selected, appState);
  }

  Future<void> _speakPlainText(String text, String lang) async {
    debugPrint('[TTS] Speech requested (plain, lang=$lang)');
    try {
      final spoken = lang == 'en'
          ? text
          : await _sarvam.translateText(
              text: text,
              sourceLang: 'en',
              targetLang: lang,
            );
      final audio = await _sarvam
          .textToSpeech(text: spoken, languageCode: lang)
          .timeout(const Duration(seconds: 15));
      if (audio != null && audio.isNotEmpty) {
        await _player.setVolume(1.0);
        final tempFile = File(
          '${Directory.systemTemp.path}/agrivyaan_nav_tts.wav',
        );
        await tempFile.writeAsBytes(audio, flush: true);
        await _player.play(DeviceFileSource(tempFile.path));
        debugPrint('[TTS] Speech started');
        return;
      }
    } catch (e) {
      debugPrint('[TTS] Sarvam plain TTS failed ($e), trying native');
    }
    try {
      await _screenChannel.invokeMethod<bool>('speakText', {
        'text': text,
        'language': lang,
      });
    } catch (_) {}
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final appState = AppStateProvider.of(context);
    if (!_requestedInitialLoad) {
      _requestedInitialLoad = true;
      WidgetsBinding.instance.addPostFrameCallback((_) async {
        if (!mounted || !appState.isLoggedIn) {
          if (mounted) await _maybeAutoExplain(appState);
          return;
        }
        if (appState.fields.isEmpty && !appState.isLoadingFields) {
          await appState.refreshFields();
        }
        if (appState.crops.isEmpty && !appState.isLoadingCrops) {
          await appState.refreshCrops();
        }
        if (appState.suggestions.isEmpty && !appState.isLoadingSuggestions) {
          await appState.refreshSuggestions();
        }
        if (mounted) await _maybeAutoExplain(appState);
      });
    } else {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _maybeAutoExplain(appState);
      });
    }
  }

  @override
  void dispose() {
    AppShellController.pendingAutoExplainTab
        .removeListener(_onPendingAutoExplain);
    _player.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    final fields = appState.fields;
    CropField? selected;
    if (fields.isNotEmpty) {
      selected = fields.firstWhere(
        (f) => f.id == _selectedFieldId,
        orElse: () => fields.first,
      );
      _selectedFieldId = selected.id;
    }

    return Scaffold(
      backgroundColor: const Color(0xFFF5F8FF),
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF0B1F3A),
        elevation: 0,
        title: const Text(
          'Crop Health',
          style: TextStyle(fontWeight: FontWeight.w800),
        ),
        actions: [
          IconButton(
            tooltip: 'Explain by voice',
            onPressed: selected == null
                ? null
                : () => _explainByVoice(selected!, appState),
            icon: Icon(
              _speaking ? Icons.stop_circle_outlined : Icons.volume_up_outlined,
            ),
          ),
          IconButton(
            tooltip: 'Refresh',
            onPressed: () async => appState.refreshAll(),
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      body: SafeArea(
        bottom: false,
        child: RefreshIndicator(
          onRefresh: () async => appState.refreshAll(),
          child: ListView(
            padding: EdgeInsets.fromLTRB(
              16,
              12,
              16,
              120 + MediaQuery.paddingOf(context).bottom,
            ),
            children: [
              if (appState.isLoadingData && fields.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 40),
                  child: Center(child: CircularProgressIndicator()),
                )
              else if (selected == null)
                _buildNoFieldCard(context)
              else ...[
                _buildFieldSelector(fields, selected),
                const SizedBox(height: 12),
                AiHighlightAnchor(
                  targetKey: 'crop_health_summary',
                  child: _buildCropSummaryCard(selected, appState),
                ),
                const SizedBox(height: 12),
                _buildSoilConditionCard(selected),
                const SizedBox(height: 12),
                AiHighlightAnchor(
                  targetKey: 'crop_health_map',
                  child: _buildMapCard(selected),
                ),
                const SizedBox(height: 12),
                _buildSuggestionsCard(context, selected, appState),
                const SizedBox(height: 12),
                _buildDroneBookingHistoryCard(context, selected, appState),
              ],
            ],
          ),
        ),
      ),
      floatingActionButton: selected == null
          ? null
          : Padding(
              padding: EdgeInsets.only(
                bottom: 74 + MediaQuery.paddingOf(context).bottom,
              ),
              child: _buildFloatingAiVoiceButton(selected, appState),
            ),
    );
  }

  Widget _buildNoFieldCard(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFDBE7F8)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'No crop added yet',
            style: TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w800,
              color: Color(0xFF0B1F3A),
            ),
          ),
          const SizedBox(height: 8),
          const Text(
            'Add your crop in the Add Crop tab.',
            style: TextStyle(color: Color(0xFF5B6B82), height: 1.4),
          ),
          const SizedBox(height: 14),
          ElevatedButton.icon(
            onPressed: () => AppShellController.tabIndex.value = 1,
            icon: const Icon(Icons.add_location_alt_outlined),
            label: const Text('Go to Add Crop'),
            style: ElevatedButton.styleFrom(
              backgroundColor: const Color(0xFF0A66FF),
              foregroundColor: Colors.white,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildFieldSelector(List<CropField> fields, CropField selected) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: const Color(0xFFDBE7F8)),
      ),
      child: DropdownButtonHideUnderline(
        child: DropdownButton<String>(
          value: selected.id,
          isExpanded: true,
          icon: const Icon(Icons.keyboard_arrow_down_rounded),
          items: fields
              .map(
                (f) => DropdownMenuItem(
                  value: f.id,
                  child: Text(f.name, overflow: TextOverflow.ellipsis),
                ),
              )
              .toList(),
          onChanged: (v) => setState(() => _selectedFieldId = v),
        ),
      ),
    );
  }

  Widget _buildCropSummaryCard(CropField field, AppState appState) {
    final crop = _cropForField(appState, field);
    final cropName = (crop?.cropName.isNotEmpty == true
        ? crop!.cropName
        : (field.crop.isNotEmpty ? field.crop : 'No crop added'));
    final variety = crop?.variety;
    final stage = crop?.growthStage ?? field.cropStage;
    final sowing = crop?.sowingDate ?? field.sowingDate;
    final days = _daysSince(sowing);
    final health = field.healthScore;
    final healthLabel = health >= 75
        ? 'Good'
        : health >= 50
        ? 'Watch'
        : 'Needs action';
    final healthColor = health >= 75
        ? const Color(0xFF0A66FF)
        : health >= 50
        ? const Color(0xFFF9A825)
        : const Color(0xFFD84315);
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Current crop',
                      style: TextStyle(
                        color: Color(0xFF5B6B82),
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      variety != null && variety.isNotEmpty
                          ? '$cropName ($variety)'
                          : cropName,
                      style: const TextStyle(
                        fontSize: 22,
                        fontWeight: FontWeight.w800,
                        color: Color(0xFF0B1F3A),
                      ),
                    ),
                  ],
                ),
              ),
              _statusChip(
                healthLabel,
                healthColor,
                health >= 75
                    ? Icons.check_circle
                    : health >= 50
                    ? Icons.visibility
                    : Icons.warning_amber_rounded,
              ),
            ],
          ),
          const SizedBox(height: 14),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              _metricChip(
                Icons.square_foot,
                'Area',
                '${field.area.toStringAsFixed(field.area % 1 == 0 ? 0 : 1)} ${field.areaUnit}',
              ),
              _metricChip(
                Icons.grass,
                'Stage',
                stage.isEmpty ? 'Not set' : stage,
              ),
              _metricChip(
                Icons.calendar_today,
                'Sowing',
                sowing.isEmpty ? 'Not set' : sowing,
              ),
              _metricChip(
                Icons.timelapse,
                'Days',
                days == null ? 'Unknown' : '$days days',
              ),
              _metricChip(Icons.favorite, 'Health', '$health / 100'),
              _metricChip(Icons.water_drop, 'Moisture', field.moistureStatus),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildSoilConditionCard(CropField field) {
    const options = ['Dry Soil', 'Slight Wet Soil', 'Wet Soil', 'Too Wet'];
    IconData iconFor(String v) {
      switch (v) {
        case 'Dry Soil':
          return Icons.wb_sunny_outlined;
        case 'Too Wet':
          return Icons.water;
        case 'Wet Soil':
          return Icons.water_drop;
        default:
          return Icons.water_drop_outlined;
      }
    }

    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.touch_app_outlined, color: Color(0xFF0A66FF)),
              SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Current soil condition',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF0B1F3A),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          const Text(
            'Tap the current field condition. The map and suggestions update automatically.',
            style: TextStyle(color: Color(0xFF5B6B82)),
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final option in options)
                ChoiceChip(
                  avatar: Icon(
                    iconFor(option),
                    size: 18,
                    color: _soilCondition == option
                        ? Colors.white
                        : const Color(0xFF0A66FF),
                  ),
                  label: Text(option),
                  selected: _soilCondition == option,
                  selectedColor: const Color(0xFF0A66FF),
                  labelStyle: TextStyle(
                    color: _soilCondition == option
                        ? Colors.white
                        : const Color(0xFF0B1F3A),
                    fontWeight: FontWeight.w600,
                  ),
                  onSelected: (_) => setState(() => _soilCondition = option),
                ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildMapCard(CropField field) {
    final zones = _zonesForDisplay(field);
    final waterZones = zones
        .where((z) => z.action == ZoneAction.water)
        .toList();
    final pestZones = zones.where((z) => z.action == ZoneAction.spray).toList();
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.satellite_alt_rounded, color: Color(0xFF0A66FF)),
              const SizedBox(width: 8),
              const Expanded(
                child: Text(
                  'Selected crop map',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF0B1F3A),
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                decoration: BoxDecoration(
                  color: const Color(0xFFEAF2FF),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: const Text(
                  'Live map',
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF0A66FF),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            waterZones.isEmpty && pestZones.isEmpty
                ? 'Only ${field.name} is shown. Field looks stable. Keep monitoring.'
                : 'Only ${field.name} is shown. ${waterZones.length} zone(s) need water, ${pestZones.length} zone(s) need pest check.',
            style: const TextStyle(color: Color(0xFF5B6B82), height: 1.35),
          ),
          const SizedBox(height: 12),
          CropFieldMap(fieldName: field.name, healthScore: field.healthScore),
          const SizedBox(height: 10),
          const Wrap(
            spacing: 10,
            runSpacing: 8,
            children: [
              _LegendDot(color: Color(0xFFD84315), label: 'Water now'),
              _LegendDot(color: Color(0xFFF9A825), label: 'Pest/Check'),
              _LegendDot(color: Color(0xFF43A047), label: 'Healthy'),
              _LegendDot(color: Color(0xFF1E88E5), label: 'Too wet/drain'),
            ],
          ),
          const SizedBox(height: 12),
          ...zones.map(_zoneTile),
        ],
      ),
    );
  }

  Widget _zoneTile(_ZoneView z) {
    final color = z.color;
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.06),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: color.withValues(alpha: 0.25)),
      ),
      child: Row(
        children: [
          Icon(
            z.action == ZoneAction.water
                ? Icons.water_drop
                : z.action == ZoneAction.spray
                ? Icons.bug_report
                : z.action == ZoneAction.drain
                ? Icons.waves
                : Icons.eco,
            color: color,
            size: 20,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  z.name,
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF0B1F3A),
                  ),
                ),
                Text(
                  z.message,
                  style: const TextStyle(
                    fontSize: 12,
                    color: Color(0xFF5B6B82),
                  ),
                ),
              ],
            ),
          ),
          Text(
            '${z.moisture.round()}%',
            style: TextStyle(fontWeight: FontWeight.w800, color: color),
          ),
        ],
      ),
    );
  }

  Widget _buildSuggestionsCard(
    BuildContext context,
    CropField field,
    AppState appState,
  ) {
    final suggestions = appState.suggestions
        .where(
          (s) =>
              s.status == 'open' &&
              (s.fieldId == null || s.fieldId.toString() == field.id),
        )
        .toList();
    final derived = _derivedSuggestions(field, appState);
    final items = [
      ...derived,
      ...suggestions.map(
        (s) => _DerivedSuggestion(
          title: s.title,
          detail: s.description,
          priority: s.priority,
          icon: Icons.tips_and_updates_outlined,
        ),
      ),
    ];
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.lightbulb_outline, color: Color(0xFFF9A825)),
              const SizedBox(width: 8),
              const Expanded(
                child: Text(
                  'Suggestions',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF0B1F3A),
                  ),
                ),
              ),
              TextButton(
                onPressed: () async {
                  try {
                    final count = await appState.generateSuggestions();
                    if (!context.mounted) return;
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(
                        content: Text(
                          count > 0
                              ? '$count new suggestion(s) created.'
                              : 'Suggestions updated.',
                        ),
                      ),
                    );
                  } catch (e) {
                    if (!context.mounted) return;
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(
                        content: Text('Could not generate suggestions: $e'),
                      ),
                    );
                  }
                },
                child: const Text('Refresh'),
              ),
            ],
          ),
          const SizedBox(height: 4),
          const Text(
            'Simple next steps for this crop. Tap speaker to hear explanation.',
            style: TextStyle(color: Color(0xFF5B6B82)),
          ),
          const SizedBox(height: 12),
          if (items.isEmpty)
            const Text(
              'No suggestions right now. Add a crop and soil report for better advice.',
              style: TextStyle(color: Color(0xFF5B6B82)),
            )
          else
            ...items.take(6).map((s) => _suggestionTile(s)),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: () {
                    Navigator.of(context).push(
                      MaterialPageRoute<void>(
                        builder: (_) => const StoresScreen(),
                      ),
                    );
                  },
                  icon: const Icon(Icons.storefront_outlined, size: 18),
                  label: const Text('Nearby Stores'),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: const Color(0xFF0A66FF),
                    side: const BorderSide(color: Color(0xFFBFDBFE)),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                    padding: const EdgeInsets.symmetric(vertical: 11),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: ElevatedButton.icon(
                  onPressed: () =>
                      _showPrintableReport(context, field, items),
                  icon: const Icon(Icons.print_rounded, size: 18),
                  label: const Text('Print Report'),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFF0A66FF),
                    foregroundColor: Colors.white,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                    padding: const EdgeInsets.symmetric(vertical: 11),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _suggestionTile(_DerivedSuggestion s) {
    final color = s.priority == 'high'
        ? const Color(0xFFD84315)
        : s.priority == 'medium'
        ? const Color(0xFFF9A825)
        : const Color(0xFF0A66FF);
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.05),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: color.withValues(alpha: 0.18)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(s.icon, color: color, size: 20),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  s.title,
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF0B1F3A),
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  s.detail,
                  style: const TextStyle(
                    fontSize: 12,
                    color: Color(0xFF5B6B82),
                    height: 1.35,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          Text(
            s.priority.toUpperCase(),
            style: TextStyle(
              fontSize: 10,
              fontWeight: FontWeight.w800,
              color: color,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildDroneBookingHistoryCard(
    BuildContext context,
    CropField field,
    AppState appState,
  ) {
    final bookings = appState.scans
        .where((scan) => scan.fieldId == field.id)
        .toList();

    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.flight_takeoff_rounded, color: Color(0xFF0A66FF)),
              SizedBox(width: 8),
              Text(
                'Drone Booking History',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                  color: Color(0xFF0B1F3A),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (bookings.isEmpty)
            Text(
              'No drone bookings for ${field.name} yet.',
              style: const TextStyle(color: Color(0xFF5B6B82)),
            )
          else
            ...bookings.map((scan) {
              final canCancelStatus =
                  scan.status == DroneScanStatus.requested ||
                  scan.status == DroneScanStatus.scheduled ||
                  scan.status == DroneScanStatus.droneAssigned;
              final canCancel = scan.canCancelAt(DateTime.now());
              return Container(
                margin: const EdgeInsets.only(bottom: 10),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFF7FAFF),
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: const Color(0xFFDBE7F8)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            scan.scanType,
                            style: const TextStyle(
                              fontWeight: FontWeight.w700,
                              color: Color(0xFF0B1F3A),
                            ),
                          ),
                        ),
                        Text(
                          scan.status.displayName,
                          style: const TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w800,
                            color: Color(0xFF0A66FF),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Scheduled: ${scan.date} @ ${scan.time}',
                      style: const TextStyle(
                        fontSize: 12,
                        color: Color(0xFF5B6B82),
                      ),
                    ),
                    if (scan.status != DroneScanStatus.cancelled)
                      Align(
                        alignment: Alignment.centerLeft,
                        child: TextButton.icon(
                          onPressed: canCancel
                              ? () => _confirmDroneBookingCancellation(
                                  context,
                                  appState,
                                  scan,
                                )
                              : null,
                          icon: const Icon(Icons.cancel_outlined, size: 18),
                          label: Text(
                            canCancel
                                ? 'Cancel booking'
                                : canCancelStatus && scan.createdAt != null
                                ? 'Cancellation window closed (8 hours)'
                                : 'Cancellation unavailable',
                          ),
                          style: TextButton.styleFrom(
                            foregroundColor: const Color(0xFFD84315),
                            disabledForegroundColor: const Color(0xFF8290A3),
                          ),
                        ),
                      ),
                  ],
                ),
              );
            }),
        ],
      ),
    );
  }

  Future<void> _confirmDroneBookingCancellation(
    BuildContext context,
    AppState appState,
    DroneScan scan,
  ) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Cancel drone booking?'),
        content: const Text(
          'You can cancel a drone booking only within 8 hours of placing it.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Keep booking'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Cancel booking'),
          ),
        ],
      ),
    );
    if (confirmed != true || !context.mounted) return;

    try {
      final cancelled = await appState.cancelDroneScan(scan.id);
      if (!context.mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            cancelled
                ? 'Drone booking cancelled.'
                : 'Unable to cancel. The 8-hour window may have expired.',
          ),
        ),
      );
    } on ApiException catch (e) {
      if (!context.mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Widget _card({required Widget child}) => Container(
    padding: const EdgeInsets.all(16),
    decoration: BoxDecoration(
      color: Colors.white,
      borderRadius: BorderRadius.circular(18),
      border: Border.all(color: const Color(0xFFDBE7F8)),
    ),
    child: child,
  );

  Widget _statusChip(String label, Color color, IconData icon) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
    decoration: BoxDecoration(
      color: color.withValues(alpha: 0.12),
      borderRadius: BorderRadius.circular(20),
    ),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 16, color: color),
        const SizedBox(width: 4),
        Text(
          label,
          style: TextStyle(
            color: color,
            fontWeight: FontWeight.w700,
            fontSize: 12,
          ),
        ),
      ],
    ),
  );

  Widget _metricChip(IconData icon, String label, String value) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
    decoration: BoxDecoration(
      color: const Color(0xFFF5F8FF),
      borderRadius: BorderRadius.circular(12),
      border: Border.all(color: const Color(0xFFDBE7F8)),
    ),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 15, color: const Color(0xFF0A66FF)),
        const SizedBox(width: 6),
        Text(
          '$label: ',
          style: const TextStyle(fontSize: 12, color: Color(0xFF5B6B82)),
        ),
        Text(
          value,
          style: const TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w700,
            color: Color(0xFF0B1F3A),
          ),
        ),
      ],
    ),
  );

  CropModel? _cropForField(AppState appState, CropField field) {
    final fieldId = int.tryParse(field.id);
    for (final crop in appState.crops) {
      if (crop.status == 'active' && fieldId != null && crop.fieldId == fieldId)
        return crop;
    }
    for (final crop in appState.crops) {
      if (fieldId != null && crop.fieldId == fieldId) return crop;
    }
    return null;
  }

  int? _daysSince(String? raw) {
    if (raw == null || raw.trim().isEmpty) return null;
    final d = DateTime.tryParse(raw.trim());
    if (d == null) return null;
    return DateTime.now().difference(DateTime(d.year, d.month, d.day)).inDays;
  }

  List<_ZoneView> _zonesForDisplay(CropField field) {
    final base = field.moistureStatus.toUpperCase() == 'LOW'
        ? 28.0
        : field.moistureStatus.toUpperCase() == 'HIGH'
        ? 68.0
        : 46.0;
    final names = ['North zone', 'East zone', 'South zone', 'West zone'];
    final moistures = [base - 10, base + 8, base - 2, base + 14];
    return List.generate(4, (i) {
      final m = moistures[i].clamp(10.0, 95.0);
      var action = ZoneAction.ok;
      var msg = 'Condition looks okay. Monitor regularly.';
      if (_soilCondition == 'Dry Soil' || _soilCondition == 'Slight Wet Soil') {
        if (m < 35) {
          action = ZoneAction.water;
          msg = 'Low moisture. Add water to this zone first.';
        } else if (m < 45) {
          action = ZoneAction.watch;
          msg = 'Moisture is dropping. Check irrigation soon.';
        }
      } else {
        // Wet Soil
        if (m > 75) {
          action = ZoneAction.drain;
          msg = 'High moisture. Avoid watering this zone.';
        } else if (i == 1) {
          action = ZoneAction.spray;
          msg = 'Warm/wet area. Scout for pest or disease before spraying.';
        }
      }
      // Use existing field zone signals when available.
      if (field.zones.isNotEmpty && i < field.zones.length) {
        final z = field.zones[i];
        final status = z.status.toLowerCase();
        if (status.contains('pest') ||
            status.contains('disease') ||
            status.contains('blight')) {
          action = ZoneAction.spray;
          msg = z.recommendation.isNotEmpty
              ? z.recommendation
              : 'Scout this zone and consult operator before spray.';
        } else if (status.contains('water') ||
            status.contains('moisture') ||
            z.moisture < 35) {
          action = ZoneAction.water;
          msg = z.recommendation.isNotEmpty
              ? z.recommendation
              : 'Water this zone first.';
        }
      }
      final color = action == ZoneAction.water
          ? const Color(0xFFD84315)
          : action == ZoneAction.spray
          ? const Color(0xFFF9A825)
          : action == ZoneAction.drain
          ? const Color(0xFF1E88E5)
          : action == ZoneAction.watch
          ? const Color(0xFFFB8C00)
          : const Color(0xFF43A047);
      return _ZoneView(
        name: names[i],
        moisture: m,
        action: action,
        color: color,
        message: msg,
      );
    });
  }

  List<_DerivedSuggestion> _derivedSuggestions(
    CropField field,
    AppState appState,
  ) {
    final out = <_DerivedSuggestion>[];
    final zones = _zonesForDisplay(field);
    final water = zones
        .where((z) => z.action == ZoneAction.water)
        .map((z) => z.name)
        .join(', ');
    final spray = zones
        .where((z) => z.action == ZoneAction.spray)
        .map((z) => z.name)
        .join(', ');
    final drain = zones
        .where((z) => z.action == ZoneAction.drain)
        .map((z) => z.name)
        .join(', ');
    if (water.isNotEmpty)
      out.add(
        _DerivedSuggestion(
          title: 'Water needed: ',
          detail: 'Soil condition is . Irrigate these zones first and recheck moisture.',
          priority: 'high',
          icon: Icons.water_drop,
        ),
      );
    if (spray.isNotEmpty)
      out.add(
        _DerivedSuggestion(
          title: 'Pest/scout check: ',
          detail: 'Check leaves in highlighted zones. Use operator advice before any spray.',
          priority: 'medium',
          icon: Icons.bug_report,
        ),
      );
    if (drain.isNotEmpty)
      out.add(
        _DerivedSuggestion(
          title: 'Drainage needed: ',
          detail: 'Too much water can harm roots. Pause irrigation and improve drainage.',
          priority: 'high',
          icon: Icons.waves,
        ),
      );
    final crop = _cropForField(appState, field);
    if (crop == null) {
      out.add(
        _DerivedSuggestion(
          title: 'Add crop for this field',
          detail:
              'Say by voice: "Add ${field.crop.isNotEmpty ? field.crop : 'wheat'} crop in ${field.name}". One active crop is enough.',
          priority: 'medium',
          icon: Icons.add_circle_outline,
        ),
      );
    } else {
      final days = _daysSince(crop.sowingDate);
      out.add(
        _DerivedSuggestion(
          title: '${crop.cropName} stage: ${crop.growthStage}',
          detail: days == null
              ? 'Update sowing date for better timing suggestions.'
              : '${crop.cropName} is $days day(s) since sowing. Check growth and moisture this week.',
          priority: 'low',
          icon: Icons.timeline,
        ),
      );
    }
    out.add(
      _DerivedSuggestion(
        title: 'Soil report check',
        detail: 'Upload soil health card for this field to get NPK/pH based fertilizer guidance.',
        priority: 'low',
        icon: Icons.description_outlined,
      ),
    );
    return out;
  }

  Widget _buildFloatingAiVoiceButton(CropField field, AppState appState) {
    final isThinking = _aiVoiceState == 'thinking';
    final isSpeaking = _aiVoiceState == 'speaking';
    final isError = _aiVoiceState == 'error';

    return Tooltip(
      message: 'Ask AgriVyaan AI',
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          onTap: () => _openAiAssistantSheet(field, appState),
          customBorder: const CircleBorder(),
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 260),
            width: 60,
            height: 60,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: LinearGradient(
                colors: isError
                    ? const [Color(0xFFDC2626), Color(0xFFEF4444)]
                    : const [Color(0xFF0A66FF), Color(0xFF3B82F6)],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              boxShadow: [
                BoxShadow(
                  color: (isError
                          ? const Color(0xFFEF4444)
                          : const Color(0xFF0A66FF))
                      .withValues(alpha: isSpeaking ? 0.55 : 0.35),
                  blurRadius: isSpeaking ? 20 : 12,
                  spreadRadius: isSpeaking ? 3 : 1,
                  offset: const Offset(0, 4),
                ),
              ],
              border: Border.all(
                color: Colors.white.withValues(alpha: 0.8),
                width: 2,
              ),
            ),
            child: Center(
              child: isThinking
                  ? const SizedBox(
                      width: 24,
                      height: 24,
                      child: CircularProgressIndicator(
                        strokeWidth: 2.5,
                        valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                      ),
                    )
                  : Icon(
                      isSpeaking
                          ? Icons.graphic_eq_rounded
                          : isError
                              ? Icons.error_outline_rounded
                              : Icons.graphic_eq_rounded,
                      color: Colors.white,
                      size: 28,
                    ),
            ),
          ),
        ),
      ),
    );
  }

  String _buildSectionBySectionExplanation(CropField field, AppState appState) {
    final zones = _zonesForDisplay(field);
    final crop = _cropForField(appState, field);
    final cropName =
        crop?.cropName ?? (field.crop.isEmpty ? 'your crop' : field.crop);
    final waterCount = zones.where((z) => z.action == ZoneAction.water).length;
    final sprayCount = zones.where((z) => z.action == ZoneAction.spray).length;
    final areaText = field.area > 0
        ? '${field.area.toStringAsFixed(2)} ${field.areaUnit}'
        : 'area unavailable';

    final buffer = StringBuffer()
      ..writeln(
          'Your selected field is ${field.name} with $cropName, covering $areaText.')
      ..writeln('Your current crop health score is ${field.healthScore} out of 100.')
      ..writeln(
          '$waterCount zone${waterCount == 1 ? '' : 's'} need watering, and $sprayCount zone${sprayCount == 1 ? '' : 's'} are marked for pest inspection.');

    for (final z in zones) {
      final moisturePct = z.moisture.round();
      final statusMsg = switch (z.action) {
        ZoneAction.water => 'Moisture is dropping, so irrigation should be checked soon.',
        ZoneAction.spray => 'Inspect this zone for possible pest or leaf stress.',
        ZoneAction.drain => 'Soil looks too wet; check drainage.',
        ZoneAction.watch => 'Monitor this area and check irrigation requirements.',
        ZoneAction.ok => 'Conditions are currently looking good.',
      };
      buffer.writeln('${z.name} Zone: Estimated moisture is $moisturePct percent. $statusMsg');
    }

    buffer.writeln(
        'Overall, current soil condition is $_soilCondition. Check the highlighted zones before taking action.');
    return buffer.toString().trim();
  }

  Future<void> _openAiAssistantSheet(CropField field, AppState appState) async {
    if (_aiVoiceState == 'idle' || _aiVoiceState == 'error') {
      unawaited(_explainByVoice(field, appState));
    }
    if (!mounted) return;
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) {
        return StatefulBuilder(
          builder: (ctx, setSheetState) {
            return Container(
              margin: const EdgeInsets.fromLTRB(12, 0, 12, 16),
              padding: const EdgeInsets.all(18),
              decoration: BoxDecoration(
                color: const Color(0xFF0B1F3A),
                borderRadius: BorderRadius.circular(24),
                border: Border.all(
                  color: const Color(0xFF3B82F6).withValues(alpha: 0.45),
                ),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.35),
                    blurRadius: 24,
                    offset: const Offset(0, 8),
                  ),
                ],
              ),
              child: SafeArea(
                top: false,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const CircleAvatar(
                          radius: 18,
                          backgroundColor: Color(0xFF0A66FF),
                          child: Icon(Icons.graphic_eq_rounded,
                              color: Colors.white, size: 20),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text(
                                'AgriVyaan AI',
                                style: TextStyle(
                                  color: Colors.white,
                                  fontWeight: FontWeight.w800,
                                  fontSize: 16,
                                ),
                              ),
                              Text(
                                _aiVoiceState == 'thinking'
                                    ? 'Preparing explanation...'
                                    : _aiVoiceState == 'speaking'
                                        ? 'Explaining ${field.name}...'
                                        : _aiVoiceState == 'paused'
                                            ? 'Paused'
                                            : _aiVoiceState == 'error'
                                                ? (_aiVoiceError ?? 'Voice unavailable')
                                                : 'Ready',
                                style: const TextStyle(
                                  color: Color(0xFF93C5FD),
                                  fontSize: 12,
                                ),
                              ),
                            ],
                          ),
                        ),
                        IconButton(
                          tooltip: 'Close',
                          onPressed: () async {
                            await _stopAllSpeech();
                            if (ctx.mounted) Navigator.of(ctx).pop();
                          },
                          icon: const Icon(Icons.close_rounded,
                              color: Colors.white70),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    ConstrainedBox(
                      constraints: const BoxConstraints(maxHeight: 200),
                      child: SingleChildScrollView(
                        child: Text(
                          _explanationText.isEmpty
                              ? 'Analyzing crop health data for ${field.name}...'
                              : _explanationText,
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 13.5,
                            height: 1.45,
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(height: 14),
                    Row(
                      children: [
                        if (_aiVoiceState == 'speaking' ||
                            _aiVoiceState == 'paused') ...[
                          Expanded(
                            child: OutlinedButton.icon(
                              onPressed: () async {
                                if (_aiVoiceState == 'speaking') {
                                  await _player.pause();
                                  if (mounted) {
                                    setState(() => _aiVoiceState = 'paused');
                                  }
                                } else {
                                  await _player.resume();
                                  if (mounted) {
                                    setState(() => _aiVoiceState = 'speaking');
                                  }
                                }
                                setSheetState(() {});
                              },
                              icon: Icon(
                                _aiVoiceState == 'speaking'
                                    ? Icons.pause_rounded
                                    : Icons.play_arrow_rounded,
                                size: 18,
                              ),
                              label: Text(_aiVoiceState == 'speaking'
                                  ? 'Pause'
                                  : 'Resume'),
                              style: OutlinedButton.styleFrom(
                                foregroundColor: Colors.white,
                                side: const BorderSide(color: Colors.white30),
                              ),
                            ),
                          ),
                          const SizedBox(width: 10),
                        ],
                        Expanded(
                          child: ElevatedButton.icon(
                            onPressed: () async {
                              if (_aiVoiceState == 'speaking' ||
                                  _aiVoiceState == 'paused' ||
                                  _aiVoiceState == 'thinking') {
                                await _stopAllSpeech();
                                setSheetState(() {});
                              } else {
                                await _explainByVoice(field, appState);
                                setSheetState(() {});
                              }
                            },
                            icon: Icon(
                              (_aiVoiceState == 'speaking' ||
                                      _aiVoiceState == 'paused')
                                  ? Icons.stop_rounded
                                  : _aiVoiceState == 'error'
                                      ? Icons.refresh_rounded
                                      : Icons.volume_up_rounded,
                              size: 18,
                            ),
                            label: Text((_aiVoiceState == 'speaking' ||
                                    _aiVoiceState == 'paused')
                                ? 'Stop'
                                : _aiVoiceState == 'error'
                                    ? 'Retry'
                                    : 'Explain'),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: const Color(0xFF0A66FF),
                              foregroundColor: Colors.white,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    );
  }

  Future<void> _stopAllSpeech() async {
    try {
      await _player.stop();
    } catch (_) {}
    try {
      await _screenChannel.invokeMethod<void>('stopSpeaking');
    } catch (_) {}
    if (mounted) {
      setState(() {
        _speaking = false;
        _aiVoiceState = 'idle';
      });
    }
  }

  Future<void> _explainByVoice(CropField field, AppState appState) async {
    debugPrint('[AI] Button tapped for field=${field.name}');
    if (_speaking) {
      await _stopAllSpeech();
      return;
    }
    debugPrint('[AI] Request started');
    final text = _buildSectionBySectionExplanation(field, appState);
    if (text.trim().isEmpty) {
      setState(() {
        _speaking = false;
        _aiVoiceState = 'error';
        _aiVoiceError = 'Empty AI response.';
      });
      return;
    }
    debugPrint('[AI] Response text length=${text.length}');
    setState(() {
      _speaking = true;
      _aiVoiceState = 'thinking';
      _explanationText = text;
      _aiVoiceError = null;
    });
    final lang = appState.currentLanguage;
    String spokenText = text;
    try {
      if (lang != 'en') {
        spokenText = await _sarvam.translateText(
          text: text,
          sourceLang: 'en',
          targetLang: lang,
        );
        if (mounted) setState(() => _explanationText = spokenText);
      }
    } catch (e) {
      debugPrint('[AI] Translation fallback to English: $e');
    }

    try {
      debugPrint('[TTS] Requesting Sarvam TTS (lang=$lang)');
      final audio = await _sarvam
          .textToSpeech(text: spokenText, languageCode: lang)
          .timeout(const Duration(seconds: 15));
      if (audio != null && audio.isNotEmpty) {
        debugPrint('[TTS] Sarvam audio received (${audio.length} bytes)');
        await _player.setVolume(1.0);
        if (mounted) setState(() => _aiVoiceState = 'speaking');
        try {
          final tempFile = File(
            '${Directory.systemTemp.path}/agrivyaan_crop_tts.wav',
          );
          await tempFile.writeAsBytes(audio, flush: true);
          await _player.play(DeviceFileSource(tempFile.path));
          debugPrint('[TTS] Speech started (DeviceFileSource)');
        } catch (_) {
          await _player.play(BytesSource(audio, mimeType: 'audio/wav'));
          debugPrint('[TTS] Speech started (BytesSource)');
        }
        _player.onPlayerComplete.first.then((_) {
          debugPrint('[TTS] Speech completed');
          if (mounted) {
            setState(() {
              _speaking = false;
              _aiVoiceState = 'idle';
            });
          }
        });
        return;
      }
      throw const SarvamApiException('Empty audio returned.');
    } catch (e, stack) {
      debugPrint('[TTS] Sarvam TTS failed ($e)\n$stack');
      final errLower = e.toString().toLowerCase();
      final isLimit = errLower.contains('429') ||
          errLower.contains('limit') ||
          errLower.contains('quota');
      if (isLimit && mounted) {
        setState(() {
          _aiVoiceError = 'Voice API limit reached — using device voice.';
        });
      }
      try {
        debugPrint('[TTS] Trying Android native TTS fallback ($lang)');
        final ok = await _screenChannel
            .invokeMethod<bool>('speakText', {
              'text': spokenText,
              'language': lang,
            })
            .timeout(const Duration(seconds: 10));
        if (ok == true) {
          debugPrint('[TTS] Native Android TTS started');
          if (mounted) setState(() => _aiVoiceState = 'speaking');
          final ms = (spokenText.split(RegExp(r'\s+')).length * 360)
              .clamp(2500, 25000);
          Future<void>.delayed(Duration(milliseconds: ms), () {
            if (mounted && _aiVoiceState == 'speaking') {
              setState(() {
                _speaking = false;
                _aiVoiceState = 'idle';
              });
            }
          });
          return;
        }
      } catch (nativeErr) {
        debugPrint('[TTS] Native TTS fallback error: $nativeErr');
      }
      if (mounted) {
        setState(() {
          _speaking = false;
          _aiVoiceState = 'error';
          _aiVoiceError = isLimit
              ? 'Voice API limit reached and device voice is unavailable.'
              : 'Voice playback unavailable. Tap Retry.';
        });
      }
    }
  }

  Future<void> _showPrintableReport(
    BuildContext context,
    CropField field,
    List<_DerivedSuggestion> items,
  ) async {
    try {
      final pdf = pw.Document();
      final generatedAt = DateTime.now().toLocal().toString().split('.').first;
      pdf.addPage(
        pw.MultiPage(
          pageFormat: PdfPageFormat.a4,
          margin: const pw.EdgeInsets.fromLTRB(32, 30, 32, 34),
          footer: (context) => pw.Container(
            alignment: pw.Alignment.centerRight,
            padding: const pw.EdgeInsets.only(top: 8),
            decoration: const pw.BoxDecoration(
              border: pw.Border(
                top: pw.BorderSide(color: PdfColors.grey300, width: 0.5),
              ),
            ),
            child: pw.Text(
              'AgriVyaan Crop Health Report  |  Page ${context.pageNumber}',
              style: const pw.TextStyle(fontSize: 8, color: PdfColors.grey600),
            ),
          ),
          build: (_) => [
            pw.Container(
              padding: const pw.EdgeInsets.all(20),
              decoration: const pw.BoxDecoration(
                color: PdfColors.blue900,
                borderRadius: pw.BorderRadius.all(pw.Radius.circular(14)),
              ),
              child: pw.Row(
                crossAxisAlignment: pw.CrossAxisAlignment.center,
                children: [
                  pw.Expanded(
                    child: pw.Column(
                      crossAxisAlignment: pw.CrossAxisAlignment.start,
                      children: [
                        pw.Text(
                          'AGRIVYAAN',
                          style: pw.TextStyle(
                            fontSize: 10,
                            letterSpacing: 1.5,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.lightBlue200,
                          ),
                        ),
                        pw.SizedBox(height: 5),
                        pw.Text(
                          'Crop Health Report',
                          style: pw.TextStyle(
                            fontSize: 22,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.white,
                          ),
                        ),
                        pw.SizedBox(height: 4),
                        pw.Text(
                          'Generated $generatedAt',
                          style: const pw.TextStyle(
                            fontSize: 9,
                            color: PdfColors.blue100,
                          ),
                        ),
                      ],
                    ),
                  ),
                  pw.Container(
                    padding: const pw.EdgeInsets.symmetric(
                      horizontal: 15,
                      vertical: 10,
                    ),
                    decoration: const pw.BoxDecoration(
                      color: PdfColors.white,
                      borderRadius: pw.BorderRadius.all(pw.Radius.circular(10)),
                    ),
                    child: pw.Column(
                      children: [
                        pw.Text(
                          '${field.healthScore}',
                          style: pw.TextStyle(
                            fontSize: 25,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.blue900,
                          ),
                        ),
                        pw.Text(
                          'HEALTH / 100',
                          style: const pw.TextStyle(
                            fontSize: 7,
                            color: PdfColors.grey700,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            pw.SizedBox(height: 18),
            pw.Row(
              children: [
                _reportInfoCard('FIELD', field.name),
                pw.SizedBox(width: 8),
                _reportInfoCard('CROP', field.crop),
                pw.SizedBox(width: 8),
                _reportInfoCard('GROWTH STAGE', field.cropStage),
              ],
            ),
            pw.SizedBox(height: 18),
            pw.Row(
              crossAxisAlignment: pw.CrossAxisAlignment.end,
              children: [
                pw.Expanded(
                  flex: 3,
                  child: pw.Container(
                    padding: const pw.EdgeInsets.all(16),
                    decoration: pw.BoxDecoration(
                      color: PdfColors.blue50,
                      border: pw.Border.all(color: PdfColors.blue100),
                      borderRadius: const pw.BorderRadius.all(
                        pw.Radius.circular(12),
                      ),
                    ),
                    child: pw.Column(
                      crossAxisAlignment: pw.CrossAxisAlignment.start,
                      children: [
                        pw.Text(
                          'Crop health comparison',
                          style: pw.TextStyle(
                            fontSize: 13,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.blue900,
                          ),
                        ),
                        pw.SizedBox(height: 3),
                        pw.Text(
                          'Previous score compared with the current field score',
                          style: const pw.TextStyle(
                            fontSize: 8,
                            color: PdfColors.grey700,
                          ),
                        ),
                        pw.SizedBox(height: 14),
                        pw.Container(
                          height: 112,
                          child: pw.Row(
                            mainAxisAlignment:
                                pw.MainAxisAlignment.spaceEvenly,
                            crossAxisAlignment: pw.CrossAxisAlignment.end,
                            children: [
                              _buildHealthScoreBar(
                                'Previous',
                                field.prevHealthScore,
                                PdfColors.lightBlue400,
                              ),
                              _buildHealthScoreBar(
                                'Current',
                                field.healthScore,
                                PdfColors.blue800,
                              ),
                            ],
                          ),
                        ),
                        pw.SizedBox(height: 8),
                        pw.Text(
                          'Change: ${field.healthScore - field.prevHealthScore >= 0 ? '+' : ''}${field.healthScore - field.prevHealthScore} points',
                          style: pw.TextStyle(
                            fontSize: 9,
                            fontWeight: pw.FontWeight.bold,
                            color: field.healthScore >= field.prevHealthScore
                                ? PdfColors.green800
                                : PdfColors.red800,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                pw.SizedBox(width: 10),
                pw.Expanded(
                  flex: 2,
                  child: pw.Container(
                    padding: const pw.EdgeInsets.all(14),
                    decoration: pw.BoxDecoration(
                      color: PdfColors.grey100,
                      borderRadius: const pw.BorderRadius.all(
                        pw.Radius.circular(12),
                      ),
                    ),
                    child: pw.Column(
                      crossAxisAlignment: pw.CrossAxisAlignment.start,
                      children: [
                        pw.Text(
                          'FIELD SNAPSHOT',
                          style: pw.TextStyle(
                            fontSize: 9,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.blue900,
                          ),
                        ),
                        pw.SizedBox(height: 10),
                        _reportSnapshotRow('Moisture', field.moistureStatus),
                        pw.SizedBox(height: 8),
                        _reportSnapshotRow('Last scan', field.lastScanDate),
                        pw.SizedBox(height: 8),
                        _reportSnapshotRow(
                          'Active alerts',
                          '${field.activeAlerts.length}',
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
            pw.SizedBox(height: 22),
            pw.Row(
              children: [
                pw.Container(
                  width: 4,
                  height: 18,
                  decoration: const pw.BoxDecoration(
                    color: PdfColors.blue600,
                    borderRadius: pw.BorderRadius.all(pw.Radius.circular(2)),
                  ),
                ),
                pw.SizedBox(width: 8),
                pw.Text(
                  'Recommendations for this crop',
                  style: pw.TextStyle(
                    fontSize: 15,
                    fontWeight: pw.FontWeight.bold,
                    color: PdfColors.blue900,
                  ),
                ),
              ],
            ),
            pw.SizedBox(height: 5),
            pw.Text(
              'Review these suggestions alongside field conditions and local agricultural guidance.',
              style: const pw.TextStyle(fontSize: 8, color: PdfColors.grey700),
            ),
            pw.SizedBox(height: 12),
            if (items.isEmpty)
              pw.Container(
                padding: const pw.EdgeInsets.all(14),
                decoration: pw.BoxDecoration(
                  color: PdfColors.green50,
                  border: pw.Border.all(color: PdfColors.green200),
                  borderRadius: const pw.BorderRadius.all(
                    pw.Radius.circular(10),
                  ),
                ),
                child: pw.Text(
                  'No active suggestions at this time. Continue monitoring the crop.',
                  style: const pw.TextStyle(
                    fontSize: 10,
                    color: PdfColors.green900,
                  ),
                ),
              )
            else
              ...items.map((suggestion) {
                final priority = suggestion.priority.toLowerCase();
                final priorityColor = priority == 'high'
                    ? PdfColors.red700
                    : priority == 'medium'
                    ? PdfColors.orange700
                    : PdfColors.blue700;
                final priorityBackground = priority == 'high'
                    ? PdfColors.red50
                    : priority == 'medium'
                    ? PdfColors.orange50
                    : PdfColors.blue50;
                return pw.Container(
                  margin: const pw.EdgeInsets.only(bottom: 9),
                  padding: const pw.EdgeInsets.all(12),
                  decoration: pw.BoxDecoration(
                    color: PdfColors.white,
                    border: pw.Border.all(color: PdfColors.grey300),
                    borderRadius: const pw.BorderRadius.all(
                      pw.Radius.circular(10),
                    ),
                  ),
                  child: pw.Row(
                    crossAxisAlignment: pw.CrossAxisAlignment.start,
                    children: [
                      pw.Container(
                        width: 4,
                        height: 36,
                        decoration: pw.BoxDecoration(
                          color: priorityColor,
                          borderRadius: const pw.BorderRadius.all(
                            pw.Radius.circular(2),
                          ),
                        ),
                      ),
                      pw.SizedBox(width: 10),
                      pw.Expanded(
                        child: pw.Column(
                          crossAxisAlignment: pw.CrossAxisAlignment.start,
                          children: [
                            pw.Text(
                              suggestion.title,
                              style: pw.TextStyle(
                                fontSize: 10,
                                fontWeight: pw.FontWeight.bold,
                                color: PdfColors.blue900,
                              ),
                            ),
                            pw.SizedBox(height: 4),
                            pw.Text(
                              suggestion.detail,
                              style: const pw.TextStyle(
                                fontSize: 9,
                                color: PdfColors.grey800,
                                lineSpacing: 2,
                              ),
                            ),
                          ],
                        ),
                      ),
                      pw.SizedBox(width: 8),
                      pw.Container(
                        padding: const pw.EdgeInsets.symmetric(
                          horizontal: 7,
                          vertical: 4,
                        ),
                        decoration: pw.BoxDecoration(
                          color: priorityBackground,
                          borderRadius: const pw.BorderRadius.all(
                            pw.Radius.circular(8),
                          ),
                        ),
                        child: pw.Text(
                          priority.toUpperCase(),
                          style: pw.TextStyle(
                            fontSize: 7,
                            fontWeight: pw.FontWeight.bold,
                            color: priorityColor,
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              }),
            pw.SizedBox(height: 8),
            pw.Text(
              'This report is based on the crop and field information currently available in AgriVyaan.',
              style: const pw.TextStyle(
                fontSize: 8,
                color: PdfColors.grey600,
              ),
            ),
          ],
        ),
      );

      final pdfBytes = await pdf.save();
      final tempDir = await getTemporaryDirectory();
      final safeFieldName = field.name.replaceAll(
        RegExp(r'[^A-Za-z0-9_-]'),
        '_',
      );
      final file = File(
        '${tempDir.path}/agrivyaan_crop_health_$safeFieldName.pdf',
      );
      await file.writeAsBytes(pdfBytes, flush: true);
      if (!context.mounted) return;
      await Share.shareXFiles(
        [XFile(file.path, mimeType: 'application/pdf')],
        subject: 'Crop Health Report - ${field.name}',
      );
    } on Exception catch (e) {
      if (!context.mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Could not create or share the report: $e')),
      );
    }
  }

  pw.Widget _reportInfoCard(String label, String value) {
    return pw.Expanded(
      child: pw.Container(
        padding: const pw.EdgeInsets.symmetric(horizontal: 10, vertical: 9),
        decoration: pw.BoxDecoration(
          color: PdfColors.grey100,
          borderRadius: const pw.BorderRadius.all(pw.Radius.circular(9)),
        ),
        child: pw.Column(
          crossAxisAlignment: pw.CrossAxisAlignment.start,
          children: [
            pw.Text(
              label,
              style: const pw.TextStyle(fontSize: 7, color: PdfColors.grey600),
            ),
            pw.SizedBox(height: 4),
            pw.Text(
              value,
              maxLines: 1,
              overflow: pw.TextOverflow.clip,
              style: pw.TextStyle(
                fontSize: 9,
                fontWeight: pw.FontWeight.bold,
                color: PdfColors.blue900,
              ),
            ),
          ],
        ),
      ),
    );
  }

  pw.Widget _reportSnapshotRow(String label, String value) {
    return pw.Column(
      crossAxisAlignment: pw.CrossAxisAlignment.start,
      children: [
        pw.Text(
          label,
          style: const pw.TextStyle(fontSize: 7, color: PdfColors.grey600),
        ),
        pw.Text(
          value,
          style: pw.TextStyle(
            fontSize: 9,
            fontWeight: pw.FontWeight.bold,
            color: PdfColors.grey900,
          ),
        ),
      ],
    );
  }

  pw.Widget _buildHealthScoreBar(String label, int score, PdfColor color) {
    final normalizedScore = score.clamp(0, 100);
    final barHeight = (normalizedScore / 100 * 72).toDouble();
    return pw.Column(
      mainAxisAlignment: pw.MainAxisAlignment.end,
      children: [
        pw.Text(
          '$score',
          style: pw.TextStyle(
            fontSize: 10,
            fontWeight: pw.FontWeight.bold,
            color: PdfColors.blue900,
          ),
        ),
        pw.SizedBox(height: 4),
        pw.Container(
          width: 48,
          height: barHeight < 2 ? 2 : barHeight,
          decoration: pw.BoxDecoration(
            color: color,
            borderRadius: const pw.BorderRadius.vertical(
              top: pw.Radius.circular(5),
            ),
          ),
        ),
        pw.SizedBox(height: 6),
        pw.Text(
          label,
          style: const pw.TextStyle(fontSize: 8, color: PdfColors.grey700),
        ),
      ],
    );
  }
}

enum ZoneAction { water, spray, drain, watch, ok }

class _ZoneView {
  final String name;
  final double moisture;
  final ZoneAction action;
  final Color color;
  final String message;
  const _ZoneView({
    required this.name,
    required this.moisture,
    required this.action,
    required this.color,
    required this.message,
  });
  String get actionLabel {
    switch (action) {
      case ZoneAction.water:
        return 'Water';
      case ZoneAction.spray:
        return 'Pest/Check';
      case ZoneAction.drain:
        return 'Drain';
      case ZoneAction.watch:
        return 'Watch';
      case ZoneAction.ok:
        return 'Healthy';
    }
  }
}

class _DerivedSuggestion {
  final String title;
  final String detail;
  final String priority;
  final IconData icon;
  const _DerivedSuggestion({
    required this.title,
    required this.detail,
    required this.priority,
    required this.icon,
  });
}

class _LegendDot extends StatelessWidget {
  final Color color;
  final String label;
  const _LegendDot({required this.color, required this.label});
  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Container(
        width: 10,
        height: 10,
        decoration: BoxDecoration(color: color, shape: BoxShape.circle),
      ),
      const SizedBox(width: 6),
      Text(
        label,
        style: const TextStyle(fontSize: 12, color: Color(0xFF5B6B82)),
      ),
    ],
  );
}
