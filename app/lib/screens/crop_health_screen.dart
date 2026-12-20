import 'package:flutter/material.dart';

import '../models/backend_models.dart';
import '../models/models.dart';
import '../services/app_state.dart';
import '../services/app_shell_controller.dart';

class CropHealthScreen extends StatefulWidget {
  const CropHealthScreen({super.key});

  @override
  State<CropHealthScreen> createState() => _CropHealthScreenState();
}

class _CropHealthScreenState extends State<CropHealthScreen> {
  String? _selectedFieldId;
  bool _requestedInitialLoad = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_requestedInitialLoad) return;
    _requestedInitialLoad = true;
    final appState = AppStateProvider.of(context);
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (!mounted || !appState.isLoggedIn) return;
      if (appState.fields.isEmpty && !appState.isLoadingFields) {
        await appState.refreshFields();
      }
      if (appState.crops.isEmpty && !appState.isLoadingCrops) {
        await appState.refreshCrops();
      }
      if (appState.suggestions.isEmpty && !appState.isLoadingSuggestions) {
        await appState.refreshSuggestions();
      }
    });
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
      backgroundColor: const Color(0xFFF3F8F2),
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF163A24),
        elevation: 0,
        title: const Text('My Crop', style: TextStyle(fontWeight: FontWeight.w800)),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            onPressed: () async {
              await appState.refreshAll();
            },
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          await appState.refreshAll();
        },
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 28),
          children: [
            _buildIntroCard(appState),
            const SizedBox(height: 12),
            if (appState.isLoadingData && fields.isEmpty)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 40),
                child: Center(child: CircularProgressIndicator()),
              )
            else if (selected == null)
              _buildNoFieldCard(context, appState)
            else ...[
              _buildFieldSelector(fields, selected),
              const SizedBox(height: 12),
              _buildCropSummaryCard(selected, appState),
              const SizedBox(height: 12),
              _buildMapCard(selected),
              const SizedBox(height: 12),
              _buildSuggestionsCard(context, selected, appState),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildIntroCard(AppState appState) {
    final name = appState.currentProfile?.name ?? 'Farmer';
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          colors: [Color(0xFF1E6F43), Color(0xFF4CAF50)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: const Color(0xFF1E6F43).withValues(alpha: 0.25),
            blurRadius: 14,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Namaste, $name',
                  style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 6),
                const Text(
                  'See your crop health, where water is needed, and what to do next.',
                  style: TextStyle(color: Color(0xFFEAF7EE), height: 1.35),
                ),
              ],
            ),
          ),
          const SizedBox(width: 12),
          Container(
            width: 54,
            height: 54,
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: 0.18),
              borderRadius: BorderRadius.circular(16),
            ),
            child: const Icon(Icons.spa_rounded, color: Colors.white, size: 30),
          ),
        ],
      ),
    );
  }

  Widget _buildNoFieldCard(BuildContext context, AppState appState) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFDCE8D8)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('No field added yet', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: Color(0xFF163A24))),
          const SizedBox(height: 8),
          const Text(
            'Add your field in My Fields, or use the voice assistant and say: "Add field North Plot with wheat in 2 acres". The agent will fill and save it for you.',
            style: TextStyle(color: Color(0xFF4F6658), height: 1.4),
          ),
          const SizedBox(height: 14),
          ElevatedButton.icon(
            onPressed: () { AppShellController.tabIndex.value = 1; },
            icon: const Icon(Icons.add_location_alt_outlined),
            label: const Text('Go to My Fields'),
            style: ElevatedButton.styleFrom(
              backgroundColor: const Color(0xFF1E6F43),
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
        border: Border.all(color: const Color(0xFFDCE8D8)),
      ),
      child: DropdownButtonHideUnderline(
        child: DropdownButton<String>(
          value: selected.id,
          isExpanded: true,
          icon: const Icon(Icons.keyboard_arrow_down_rounded),
          items: fields
              .map((f) => DropdownMenuItem(value: f.id, child: Text(f.name, overflow: TextOverflow.ellipsis)))
              .toList(),
          onChanged: (v) => setState(() => _selectedFieldId = v),
        ),
      ),
    );
  }

  Widget _buildCropSummaryCard(CropField field, AppState appState) {
    final crop = _cropForField(appState, field);
    final cropName = (crop?.cropName.isNotEmpty == true ? crop!.cropName : (field.crop.isNotEmpty ? field.crop : 'No crop added'));
    final variety = crop?.variety;
    final stage = crop?.growthStage ?? field.cropStage;
    final sowing = crop?.sowingDate ?? field.sowingDate;
    final days = _daysSince(sowing);
    final health = field.healthScore;
    final healthLabel = health >= 75 ? 'Good' : health >= 50 ? 'Watch' : 'Needs action';
    final healthColor = health >= 75 ? const Color(0xFF2E7D32) : health >= 50 ? const Color(0xFFF9A825) : const Color(0xFFD84315);

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFDCE8D8)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Current crop', style: TextStyle(color: Color(0xFF5E7266), fontSize: 12, fontWeight: FontWeight.w600)),
                    const SizedBox(height: 4),
                    Text(
                      variety != null && variety.isNotEmpty ? '$cropName ($variety)' : cropName,
                      style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: Color(0xFF163A24)),
                    ),
                  ],
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                decoration: BoxDecoration(
                  color: healthColor.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Row(mainAxisSize: MainAxisSize.min, children: [
                  Icon(health >= 75 ? Icons.check_circle : health >= 50 ? Icons.visibility : Icons.warning_amber_rounded, size: 16, color: healthColor),
                  const SizedBox(width: 4),
                  Text(healthLabel, style: TextStyle(color: healthColor, fontWeight: FontWeight.w700, fontSize: 12)),
                ]),
              ),
            ],
          ),
          const SizedBox(height: 14),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              _metricChip(Icons.square_foot, 'Area', '${field.area.toStringAsFixed(field.area % 1 == 0 ? 0 : 1)} ${field.areaUnit}'),
              _metricChip(Icons.grass, 'Stage', stage.isEmpty ? 'Not set' : stage),
              _metricChip(Icons.calendar_today, 'Sowing', sowing.isEmpty ? 'Not set' : sowing),
              _metricChip(Icons.timelapse, 'Days', days == null ? 'Unknown' : '$days days'),
              _metricChip(Icons.favorite, 'Health', '$health / 100'),
              _metricChip(Icons.water_drop, 'Moisture', field.moistureStatus),
            ],
          ),
          if (crop == null) ...[
            const SizedBox(height: 12),
            Text(
              'Only one active crop is kept per field. Add it by voice: "Add wheat crop in ${field.name}".',
              style: TextStyle(color: Colors.brown.shade700, fontSize: 12),
            ),
          ],
        ],
      ),
    );
  }

  Widget _metricChip(IconData icon, String label, String value) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      decoration: BoxDecoration(
        color: const Color(0xFFF6FAF5),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: const Color(0xFFE3ECE0)),
      ),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Icon(icon, size: 15, color: const Color(0xFF2E7D32)),
        const SizedBox(width: 6),
        Text('$label: ', style: const TextStyle(fontSize: 12, color: Color(0xFF5E7266))),
        Flexible(child: Text(value, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Color(0xFF163A24)))),
      ]),
    );
  }

  Widget _buildMapCard(CropField field) {
    final zones = _zonesForDisplay(field);
    final waterZones = zones.where((z) => z.needsWater).toList();
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFDCE8D8)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.map_outlined, color: Color(0xFF1E6F43)),
              SizedBox(width: 8),
              Expanded(child: Text('Field map (where water is needed)', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w800, color: Color(0xFF163A24)))),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            waterZones.isEmpty
                ? 'No urgent water-stress zone detected right now. Keep checking moisture.'
                : '${waterZones.length} zone(s) need water first. Red/orange areas show where to irrigate.',
            style: const TextStyle(color: Color(0xFF5E7266), height: 1.35),
          ),
          const SizedBox(height: 14),
          SizedBox(
            height: 250,
            child: Center(
              child: _Field3DMap(zones: zones),
            ),
          ),
          const SizedBox(height: 12),
          Wrap(spacing: 10, runSpacing: 8, children: const [
            _LegendDot(color: Color(0xFFD84315), label: 'Needs water now'),
            _LegendDot(color: Color(0xFFF9A825), label: 'Watch'),
            _LegendDot(color: Color(0xFF43A047), label: 'Healthy'),
          ]),
          const SizedBox(height: 12),
          ...zones.map((z) => _zoneTile(z)),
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
          Icon(z.needsWater ? Icons.water_drop : Icons.eco, color: color, size: 20),
          const SizedBox(width: 10),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(z.name, style: const TextStyle(fontWeight: FontWeight.w700, color: Color(0xFF163A24))),
              Text(z.message, style: const TextStyle(fontSize: 12, color: Color(0xFF5E7266))),
            ]),
          ),
          Text('${z.moisture.round()}%', style: TextStyle(fontWeight: FontWeight.w800, color: color)),
        ],
      ),
    );
  }

  Widget _buildSuggestionsCard(BuildContext context, CropField field, AppState appState) {
    final suggestions = appState.suggestions
        .where((s) => s.status == 'open' && (s.fieldId == null || s.fieldId.toString() == field.id))
        .toList();
    final derived = _derivedSuggestions(field, appState);
    final items = [...derived, ...suggestions.map((s) => _DerivedSuggestion(title: s.title, detail: s.description, priority: s.priority, icon: Icons.tips_and_updates_outlined))];
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFDCE8D8)),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          const Icon(Icons.lightbulb_outline, color: Color(0xFFF9A825)),
          const SizedBox(width: 8),
          const Expanded(child: Text('Suggestions', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w800, color: Color(0xFF163A24)))),
          TextButton(
            onPressed: () async {
              try {
                final count = await appState.generateSuggestions();
                if (!context.mounted) return;
                ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(count > 0 ? '$count new suggestion(s) created.' : 'Suggestions are up to date.')));
              } catch (e) {
                if (!context.mounted) return;
                ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Could not generate suggestions: $e')));
              }
            },
            child: const Text('Refresh'),
          ),
        ]),
        const SizedBox(height: 4),
        const Text('Simple next steps for this crop. Red/water alerts come first.', style: TextStyle(color: Color(0xFF5E7266))),
        const SizedBox(height: 12),
        if (items.isEmpty)
          const Text('No suggestions right now. Add a crop and soil report to get better advice.', style: TextStyle(color: Color(0xFF5E7266)))
        else
          ...items.take(6).map((s) => _suggestionTile(s)),
      ]),
    );
  }

  Widget _suggestionTile(_DerivedSuggestion s) {
    final color = s.priority == 'high' ? const Color(0xFFD84315) : s.priority == 'medium' ? const Color(0xFFF9A825) : const Color(0xFF2E7D32);
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: color.withValues(alpha: 0.05), borderRadius: BorderRadius.circular(14), border: Border.all(color: color.withValues(alpha: 0.18))),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(s.icon, color: color, size: 20),
        const SizedBox(width: 10),
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(s.title, style: const TextStyle(fontWeight: FontWeight.w700, color: Color(0xFF163A24))),
          const SizedBox(height: 3),
          Text(s.detail, style: const TextStyle(fontSize: 12, color: Color(0xFF5E7266), height: 1.35)),
        ])),
        const SizedBox(width: 8),
        Text(s.priority.toUpperCase(), style: TextStyle(fontSize: 10, fontWeight: FontWeight.w800, color: color)),
      ]),
    );
  }

  CropModel? _cropForField(AppState appState, CropField field) {
    final fieldId = int.tryParse(field.id);
    for (final crop in appState.crops) {
      if (crop.status == 'active' && fieldId != null && crop.fieldId == fieldId) return crop;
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
    if (field.zones.isNotEmpty) {
      return field.zones.asMap().entries.map((e) {
        final z = e.value;
        final moisture = z.moisture;
        final needsWater = moisture < 35 || z.status.toLowerCase().contains('water') || z.status.toLowerCase().contains('moisture') || z.risk.toLowerCase() == 'high';
        final watch = !needsWater && (moisture < 45 || z.risk.toLowerCase() == 'moderate' || z.risk.toLowerCase() == 'medium');
        final color = needsWater ? const Color(0xFFD84315) : watch ? const Color(0xFFF9A825) : const Color(0xFF43A047);
        final msg = needsWater
            ? 'Water needed here. ${z.recommendation.isNotEmpty ? z.recommendation : "Irrigate this area first."}'
            : watch
                ? 'Watch this area. ${z.recommendation.isNotEmpty ? z.recommendation : "Check soil moisture soon."}'
                : 'Healthy. ${z.recommendation.isNotEmpty ? z.recommendation : "No action needed now."}';
        return _ZoneView(name: z.name.isEmpty ? 'Zone ${e.key + 1}' : z.name, moisture: moisture, needsWater: needsWater, watch: watch, color: color, message: msg);
      }).toList();
    }
    // Fallback zones from field-level values so the map is always useful.
    final base = field.moistureStatus.toUpperCase() == 'LOW' ? 28.0 : field.moistureStatus.toUpperCase() == 'HIGH' ? 62.0 : 46.0;
    final values = [base - 10, base + 8, base - 2, base + 14];
    return List.generate(4, (i) {
      final m = values[i].clamp(12.0, 90.0);
      final needsWater = m < 35;
      final watch = !needsWater && m < 45;
      final color = needsWater ? const Color(0xFFD84315) : watch ? const Color(0xFFF9A825) : const Color(0xFF43A047);
      final name = ['North', 'East', 'South', 'West'][i];
      return _ZoneView(
        name: '$name zone',
        moisture: m,
        needsWater: needsWater,
        watch: watch,
        color: color,
        message: needsWater ? 'Low moisture. Add water to this zone first.' : watch ? 'Moisture is dropping. Check soon.' : 'Moisture looks okay.',
      );
    });
  }

  List<_DerivedSuggestion> _derivedSuggestions(CropField field, AppState appState) {
    final out = <_DerivedSuggestion>[];
    final zones = _zonesForDisplay(field);
    final waterZones = zones.where((z) => z.needsWater).toList();
    if (waterZones.isNotEmpty) {
      out.add(_DerivedSuggestion(
        title: 'Water ${waterZones.map((z) => z.name).join(', ')}',
        detail: 'These zones have low moisture. Irrigate them first, then check moisture again after watering.',
        priority: 'high',
        icon: Icons.water_drop,
      ));
    }
    final crop = _cropForField(appState, field);
    if (crop == null) {
      out.add(_DerivedSuggestion(
        title: 'Add your crop details',
        detail: 'Use voice: "Add ${field.crop.isNotEmpty ? field.crop : 'wheat'} crop in ${field.name}" or add it from the field screen. Only one active crop is needed per field.',
        priority: 'medium',
        icon: Icons.add_circle_outline,
      ));
    } else {
      final days = _daysSince(crop.sowingDate);
      if (days != null && days >= 0) {
        out.add(_DerivedSuggestion(
          title: 'Crop stage: ${crop.growthStage}',
          detail: '${crop.cropName} was sown $days day(s) ago. Check crop growth and update the stage after field visit.',
          priority: 'low',
          icon: Icons.timeline,
        ));
      }
    }
    if (field.moistureStatus.toUpperCase() == 'LOW') {
      out.add(_DerivedSuggestion(
        title: 'Low moisture detected',
        detail: 'Field moisture is low. Check soil before the next irrigation and avoid over-watering healthy zones.',
        priority: 'high',
        icon: Icons.opacity,
      ));
    }
    return out;
  }
}

class _DerivedSuggestion {
  final String title;
  final String detail;
  final String priority;
  final IconData icon;
  const _DerivedSuggestion({required this.title, required this.detail, required this.priority, required this.icon});
}

class _ZoneView {
  final String name;
  final double moisture;
  final bool needsWater;
  final bool watch;
  final Color color;
  final String message;
  const _ZoneView({required this.name, required this.moisture, required this.needsWater, required this.watch, required this.color, required this.message});
}

class _LegendDot extends StatelessWidget {
  final Color color;
  final String label;
  const _LegendDot({required this.color, required this.label});
  @override
  Widget build(BuildContext context) {
    return Row(mainAxisSize: MainAxisSize.min, children: [
      Container(width: 10, height: 10, decoration: BoxDecoration(color: color, shape: BoxShape.circle)),
      const SizedBox(width: 6),
      Text(label, style: const TextStyle(fontSize: 12, color: Color(0xFF5E7266))),
    ]);
  }
}

class _Field3DMap extends StatelessWidget {
  final List<_ZoneView> zones;
  const _Field3DMap({required this.zones});

  @override
  Widget build(BuildContext context) {
    final cells = List<_ZoneView>.from(zones);
    while (cells.length < 4) {
      cells.add(const _ZoneView(name: 'Zone', moisture: 50, needsWater: false, watch: false, color: Color(0xFF43A047), message: 'No data'));
    }
    final display = cells.take(4).toList();
    return Transform(
      alignment: Alignment.center,
      transform: Matrix4.identity()
        ..setEntry(3, 2, 0.001)
        ..rotateX(-0.95)
        ..rotateZ(-0.18),
      child: Container(
        width: 260,
        height: 260,
        padding: const EdgeInsets.all(10),
        decoration: BoxDecoration(
          color: const Color(0xFF8D6E63),
          borderRadius: BorderRadius.circular(18),
          boxShadow: const [
            BoxShadow(color: Color(0x33000000), blurRadius: 18, offset: Offset(0, 16)),
            BoxShadow(color: Color(0xFF6D4C41), offset: Offset(10, 10), blurRadius: 0),
          ],
        ),
        child: GridView.count(
          physics: const NeverScrollableScrollPhysics(),
          crossAxisCount: 2,
          mainAxisSpacing: 8,
          crossAxisSpacing: 8,
          children: [
            for (final z in display)
              AnimatedContainer(
                duration: const Duration(milliseconds: 250),
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    colors: [z.color.withValues(alpha: 0.95), z.color.withValues(alpha: 0.72)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: Colors.white.withValues(alpha: 0.7), width: 1.2),
                  boxShadow: [
                    BoxShadow(color: z.color.withValues(alpha: 0.45), blurRadius: z.needsWater ? 14 : 4, spreadRadius: z.needsWater ? 1 : 0),
                  ],
                ),
                child: Stack(
                  children: [
                    Positioned(
                      left: 8,
                      top: 8,
                      child: Text(z.name.split(' ').first, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w800, fontSize: 12)),
                    ),
                    Center(
                      child: Column(mainAxisSize: MainAxisSize.min, children: [
                        Icon(z.needsWater ? Icons.water_drop : z.watch ? Icons.warning_amber_rounded : Icons.check_circle, color: Colors.white, size: 24),
                        const SizedBox(height: 4),
                        Text(z.needsWater ? 'Water' : z.watch ? 'Watch' : 'OK', style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 11)),
                      ]),
                    ),
                    Positioned(
                      right: 8,
                      bottom: 8,
                      child: Text('${z.moisture.round()}%', style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700)),
                    ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}



