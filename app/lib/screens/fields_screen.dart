import 'package:flutter/material.dart';
import '../models/farm_field.dart';
import '../models/models.dart';
import '../services/app_state.dart';
import '../services/field_storage_service.dart';
import '../services/demo_data.dart';
import '../utils/app_theme.dart';
import '../widgets/custom_widgets.dart';
import '../widgets/field_card.dart';
import 'add_field_screen.dart';
import 'field_explorer_screen.dart';
import 'field_overview_screen.dart';
import 'reports_screen.dart';
import 'scans_screen.dart';

/// Displays all farm fields with search, add, navigation, and integration with AppState.
class FieldsScreen extends StatefulWidget {
  final List<FarmField>? fields;
  final FieldStorageService? storageService;

  const FieldsScreen({super.key, this.fields, this.storageService});

  @override
  State<FieldsScreen> createState() => _FieldsScreenState();

  static void showAddFieldDialog(
    BuildContext context,
    AppState appState,
  ) async {
    final storageService = FieldStorageService();
    final currentFarmFields = appState.fields
        .map((f) => FarmField.fromCropField(f))
        .toList();
    await Navigator.push<FarmField>(
      context,
      MaterialPageRoute(
        builder: (_) => AddFieldScreen(
          fields: currentFarmFields,
          storageService: storageService,
          defaultFid: appState.currentFid,
          defaultUserName: appState.currentProfile?.name ?? 'Farmer',
        ),
      ),
    );
  }

  static void showGlobalRecordActionModal(
    BuildContext context,
    AppState appState,
  ) {
    if (appState.fields.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please register a field first.')),
      );
      return;
    }

    String selectedFieldId = appState.fields.first.id;
    CropField selectedField = appState.fields.first;
    String selectedZoneId = selectedField.zones.isNotEmpty
        ? selectedField.zones.first.id
        : 'z1';
    final notesController = TextEditingController();

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (context) {
        return StatefulBuilder(
          builder: (context, setModalState) {
            return Padding(
              padding: EdgeInsets.only(
                bottom: MediaQuery.of(context).viewInsets.bottom,
                top: 24,
                left: 24,
                right: 24,
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Record Treatment / Action',
                    style: TextStyle(
                        fontWeight: FontWeight.bold,
                        fontSize: 18,
                      color: Colors.blue.shade800,
                    ),
                  ),
                  const SizedBox(height: 16),
                  DropdownButtonFormField<String>(
                    isExpanded: true,
                    initialValue: selectedFieldId,
                    items: appState.fields
                        .map(
                          (f) => DropdownMenuItem(
                            value: f.id,
                            child: Text(f.name),
                          ),
                        )
                        .toList(),
                    onChanged: (val) {
                      setModalState(() {
                        selectedFieldId = val!;
                        selectedField = appState.fields.firstWhere(
                          (f) => f.id == selectedFieldId,
                        );
                        selectedZoneId = selectedField.zones.isNotEmpty
                            ? selectedField.zones.first.id
                            : 'z1';
                      });
                    },
                    decoration: const InputDecoration(
                      labelText: 'Select Field',
                    ),
                  ),
                  const SizedBox(height: 12),
                  DropdownButtonFormField<String>(
                    isExpanded: true,
                    initialValue: selectedZoneId,
                    items: selectedField.zones
                        .map(
                          (z) => DropdownMenuItem(
                            value: z.id,
                            child: Text(z.name),
                          ),
                        )
                        .toList(),
                    onChanged: (val) {
                      setModalState(() {
                        selectedZoneId = val!;
                      });
                    },
                    decoration: const InputDecoration(labelText: 'Select Zone'),
                  ),
                  const SizedBox(height: 16),
                  TextField(
                    controller: notesController,
                    decoration: const InputDecoration(
                      labelText:
                          'Actions/Notes taken (e.g. Applied Drip Irrigation)',
                      border: OutlineInputBorder(),
                    ),
                    maxLines: 2,
                  ),
                  const SizedBox(height: 24),
                  Row(
                    children: [
                      Expanded(
                        child: OutlinedButton(
                          onPressed: () => Navigator.pop(context),
                          child: const Text('Cancel'),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: ElevatedButton(
                          onPressed: () {
                            if (notesController.text.isNotEmpty) {
                              final zone = selectedField.zones.firstWhere(
                                  (z) => z.id == selectedZoneId,
                                orElse: () => selectedField.zones.first,
                              );
                              appState.recordAction(
                                fieldId: selectedField.id,
                                title: notesController.text,
                                category:
                                    zone.status.toLowerCase().contains(
                                      'moisture',
                                    )
                                    ? 'Water'
                                    : 'Nutrient',
                                zoneName: zone.name,
                                notes: 'Farmer action applied at zone. Simulation pipeline activated.',
                                beforeState: {
                                  'Moisture':
                                      '${zone.moisture.toStringAsFixed(0)}%',
                                  'Stress': zone.status.toUpperCase(),
                                },
                              );
                              Navigator.pop(context);
                              ScaffoldMessenger.of(context).showSnackBar(
                                const SnackBar(
                                    content: Text(
                                    'Action recorded successfully! Simulation activated.',
                                  ),
                                ),
                              );
                            }
                          },
                          style: ElevatedButton.styleFrom(
                            backgroundColor: AppTheme.primaryBlue,
                          ),
                          child: const Text(
                            'Save Action',
                            style: TextStyle(color: Colors.white),
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 24),
                ],
              ),
            );
          },
        );
      },
    );
  }
}

class _FieldsScreenState extends State<FieldsScreen> {
  final FieldStorageService _storageService = FieldStorageService();
  List<FarmField> _fields = [];
  String _searchQuery = '';
  final TextEditingController _searchController = TextEditingController();
  bool _isLoading = true;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _loadFields());
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _loadFields() async {
    setState(() => _isLoading = true);

    // If explicit fields were passed in constructor
    if (widget.fields != null && widget.fields!.isNotEmpty) {
      setState(() {
        _fields = List.from(widget.fields!);
        _isLoading = false;
      });
      return;
    }

    AppState? appState;
    try {
      appState = AppStateProvider.of(context);
    } catch (_) {}
    if (!mounted) return;

    if (appState != null && appState.isLoggedIn) {
      await appState.refreshFields(silent: true);
      if (!mounted) return;
      setState(() {
        _fields =
            appState!.fields.map((f) => FarmField.fromCropField(f)).toList();
        _isLoading = false;
      });
      return;
    }

    final currentFid = appState?.currentFid;
    if (currentFid != null && currentFid.isNotEmpty) {
      List<FarmField> loaded = await (widget.storageService ?? _storageService)
          .loadFields(fid: currentFid);
      if (!mounted) return;
      setState(() {
        _fields = loaded;
        _isLoading = false;
      });
      return;
    }

    // Unauthenticated/demo fallback
    List<FarmField> loaded = await (widget.storageService ?? _storageService)
        .loadFields();
    if (!mounted) return;

    setState(() {
      _fields = loaded;
      _isLoading = false;
    });
  }

  List<FarmField> _getCombinedFields(AppState? appState) {
    if (appState != null && appState.isLoggedIn) {
      return appState.fields.map((f) => FarmField.fromCropField(f)).toList();
    }
    if (appState != null && appState.fields.isNotEmpty) {
      return appState.fields.map((f) => FarmField.fromCropField(f)).toList();
    }
    return _fields;
  }

  List<FarmField> _filterFields(List<FarmField> allFields) {
    if (_searchQuery.isEmpty) return allFields;
    final q = _searchQuery.toLowerCase();
    return allFields.where((f) {
      return f.name.toLowerCase().contains(q) ||
          f.crop.toLowerCase().contains(q) ||
          f.location.toLowerCase().contains(q);
    }).toList();
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    final allFields = _getCombinedFields(appState);
    final filtered = _filterFields(allFields);

    return Scaffold(
      backgroundColor: AppTheme.scaffoldBackground,
      appBar: AppBar(
        title: const Text('My Fields'),
        actions: [
          IconButton(
            tooltip: 'Offline Field Explorer',
            onPressed: () {
              Navigator.push(
                context,
                MaterialPageRoute(
                  builder: (_) => const FieldExplorerScreen(),
                ),
              );
            },
            icon: const Icon(Icons.travel_explore_rounded),
          ),
          Padding(
            padding: const EdgeInsets.only(right: 6),
            child: OutlinedButton.icon(
              onPressed: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (_) => const ScansScreen(),
                  ),
                );
              },
              icon: const Icon(Icons.flight_takeoff_rounded, size: 18),
              label: const Text('Book Drone'),
              style: OutlinedButton.styleFrom(
                foregroundColor: AppTheme.primaryBlue,
                side: const BorderSide(color: AppTheme.primaryBlue),
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 10,
                ),
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.only(right: 8),
            child: ElevatedButton.icon(
              onPressed: () => _addField(appState),
              icon: const Icon(Icons.add, size: 20),
              label: const Text('Add Field'),
              style: ElevatedButton.styleFrom(
                padding: const EdgeInsets.symmetric(
                  horizontal: 14,
                  vertical: 10,
                ),
              ),
            ),
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            // Search bar
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
              child: TextField(
                controller: _searchController,
                onChanged: (v) => setState(() => _searchQuery = v),
                decoration: InputDecoration(
                  hintText: 'Search fields by name, crop, or location...',
                  prefixIcon: const Icon(
                    Icons.search,
                    color: AppTheme.textLight,
                  ),
                  suffixIcon: _searchQuery.isNotEmpty
                      ? IconButton(
                          icon: const Icon(Icons.clear, size: 20),
                          onPressed: () {
                            _searchController.clear();
                            setState(() => _searchQuery = '');
                          },
                        )
                      : null,
                ),
              ),
            ),
            // Fields list
            Expanded(
              child: _isLoading
                  ? const Center(
                      child: CircularProgressIndicator(
                        color: AppTheme.primaryBlue,
                      ),
                    )
                  : filtered.isEmpty
                      ? _buildEmptyState(appState)
                      : RefreshIndicator(
                      color: AppTheme.primaryBlue,
                          onRefresh: _loadFields,
                          child: ListView(
                            padding: const EdgeInsets.only(top: 4, bottom: 24),
                            children: [
                              ...filtered.map(
                                (field) => FieldCard(
                                  field: field,
                                  onTap: () => _openField(field),
                                ),
                              ),
                              _buildFieldReportsSection(filtered, appState),
                            ],
                          ),
                        ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildFieldReportsSection(List<FarmField> fields, AppState? appState) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 20, 16, 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Expanded(
                child: Text(
                  'Field Reports',
                  style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF12325B),
                  ),
                ),
              ),
              Text(
                '${fields.length} ${fields.length == 1 ? 'field' : 'fields'}',
                style: const TextStyle(
                  color: AppTheme.textLight,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ],
          ),
          const SizedBox(height: 4),
          const Text(
            'Tap a field to view its saved analysis and soil reports.',
            style: TextStyle(color: AppTheme.textLight, fontSize: 13),
          ),
          const SizedBox(height: 12),
          ...fields.map((field) {
            final cards = appState?.getCardsForField(field.id) ?? const [];
            final reportSubtitle = cards.isEmpty
                ? '${field.crop} · ${field.area.toStringAsFixed(1)} acres'
                : '${cards.length} soil ${cards.length == 1 ? 'report' : 'reports'} · ${field.crop}';
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14),
              ),
              child: ListTile(
                leading: Container(
                  width: 42,
                  height: 42,
                  decoration: BoxDecoration(
                    color: AppTheme.primaryBlue.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: const Icon(
                    Icons.assessment_outlined,
                    color: AppTheme.primaryBlue,
                  ),
                ),
                title: Text(
                  '${field.name} report',
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF12325B),
                  ),
                ),
                subtitle: Text(
                  reportSubtitle,
                  style: const TextStyle(color: AppTheme.textLight),
                ),
                trailing: const Icon(
                  Icons.chevron_right_rounded,
                  color: AppTheme.textLight,
                ),
                onTap: () {
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => ReportsScreen(initialFieldId: field.id),
                    ),
                  );
                },
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildEmptyState(AppState? appState) {
    if (_searchQuery.isNotEmpty) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.search_off_rounded, size: 64, color: AppTheme.textLight),
            const SizedBox(height: 12),
            Text(
              'No fields match "$_searchQuery"',
              style: const TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w600,
                color: AppTheme.textSecondary,
              ),
            ),
          ],
        ),
      );
    }

    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 80,
            height: 80,
            decoration: BoxDecoration(
              color: AppTheme.primaryBlueSurface,
              borderRadius: BorderRadius.circular(20),
            ),
            child: const Icon(
              Icons.landscape_outlined,
              size: 44,
              color: AppTheme.primaryBlue,
            ),
          ),
          const SizedBox(height: 16),
          const Text(
            'No Fields Registered Yet',
            style: TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.w700,
              color: AppTheme.textPrimary,
            ),
          ),
          const SizedBox(height: 8),
          const Padding(
            padding: EdgeInsets.symmetric(horizontal: 40),
            child: Text(
              'Add your first field to start monitoring crop health, soil moisture, and zone data.',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 14,
                color: AppTheme.textSecondary,
                height: 1.5,
              ),
            ),
          ),
          const SizedBox(height: 20),
          ElevatedButton.icon(
            onPressed: () => _addField(appState),
            icon: const Icon(Icons.add),
            label: const Text('Add Your First Field'),
          ),
        ],
      ),
    );
  }

  void _addField(AppState? appState) async {
    final storage = widget.storageService ?? _storageService;
    final currentFarmFields = appState != null
        ? appState.fields.map((f) => FarmField.fromCropField(f)).toList()
        : _fields;

    final result = await Navigator.push<FarmField>(
      context,
      MaterialPageRoute(
        builder: (_) => AddFieldScreen(
          fields: currentFarmFields,
          storageService: storage,
          defaultFid: appState?.currentFid,
          defaultUserName: appState?.currentProfile?.name ?? 'Farmer',
        ),
      ),
    );
    if (result != null) {
      if (appState != null) {
        await appState.refreshFields(silent: true);
      }
      await _loadFields();
    }
  }

  void _openField(FarmField field) async {
    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => FieldOverviewScreen(
          field: field,
          fields: _fields,
          storageService: widget.storageService ?? _storageService,
        ),
      ),
    );
    await _loadFields();
  }
}

// --- FIELD DETAIL SCREEN (From Upstream) ---
class FieldDetailScreen extends StatefulWidget {
  final String fieldId;

  const FieldDetailScreen({super.key, required this.fieldId});

  @override
  State<FieldDetailScreen> createState() => _FieldDetailScreenState();
}

class _FieldDetailScreenState extends State<FieldDetailScreen>
    with SingleTickerProviderStateMixin {
  late TabController _tabController;
  Zone? _selectedZone;
  final _actionNotesController = TextEditingController();

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 4, vsync: this);
  }

  @override
  void dispose() {
    _tabController.dispose();
    _actionNotesController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);

    // Check if field exists
    final fieldExists = appState.fields.any((f) => f.id == widget.fieldId);
    if (!fieldExists) {
      return Scaffold(
        appBar: AppBar(title: const Text('Field Details')),
        body: const Center(child: Text('Field not found.')),
      );
    }

    final field = appState.fields.firstWhere((f) => f.id == widget.fieldId);
    final fieldActions = appState.actions
        .where((a) => a.fieldId == field.id)
        .toList();
    final fieldScans = appState.scans
        .where((s) => s.fieldId == field.id)
        .toList();

    return Scaffold(
      backgroundColor: Colors.grey.shade50,
      appBar: AppBar(
        title: Text(field.name),
        backgroundColor: Colors.white,
        foregroundColor: Colors.black,
        elevation: 0,
        bottom: TabBar(
          controller: _tabController,
          labelColor: AppTheme.primaryBlue,
          unselectedLabelColor: Colors.grey.shade600,
          indicatorColor: AppTheme.primaryBlue,
          tabs: const [
            Tab(text: 'Overview'),
            Tab(text: 'IoT Sensors'),
            Tab(text: 'Actions'),
            Tab(text: 'Scans'),
          ],
        ),
      ),
      body: TabBarView(
        controller: _tabController,
        children: [
          // 1. Overview & Map
          _buildOverviewTab(context, appState, field, fieldActions),
          // 2. IoT Sensors
          _buildSensorsTab(context, field),
          // 3. Actions History
          _buildActionsTab(context, appState, field, fieldActions),
          // 4. Scans History
          _buildScansTab(context, fieldScans),
        ],
      ),
    );
  }

  Widget _buildOverviewTab(
    BuildContext context,
    AppState appState,
    CropField field,
    List<ActionEntry> actions,
  ) {
    final feedbackAction = actions.firstWhere(
      (a) => a.title.contains('Irrigation') || a.beforeState != null,
      orElse: () => actions.isNotEmpty
          ? actions.first
          : ActionEntry(
              id: '',
              fieldId: '',
              title: '',
              category: '',
              zoneName: '',
              date: '',
              notes: '',
              isCompleted: false,
            ),
    );

    return SingleChildScrollView(
      padding: const EdgeInsets.all(16.0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Crop lifecycle card
          Card(
            elevation: 0,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(12),
              side: BorderSide(color: Colors.grey.shade200),
            ),
            child: Padding(
              padding: const EdgeInsets.all(16.0),
              child: Row(
                children: [
                  HealthScoreCircle(
                      score: field.healthScore,
                      prevScore: field.prevHealthScore,
                    size: 100,
                  ),
                  const SizedBox(width: 24),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          field.crop.toUpperCase(),
                          style: const TextStyle(
                              fontWeight: FontWeight.bold,
                            color: AppTheme.primaryBlue,
                            fontSize: 13,
                          ),
                        ),
                        Text(
                          'Stage: ${field.cropStage}',
                          style: const TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 16,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'Sown on: ${field.sowingDate}',
                          style: TextStyle(
                            color: Colors.grey.shade600,
                            fontSize: 12,
                          ),
                        ),
                        Text(
                          'Moisture status: ${field.moistureStatus}',
                          style: TextStyle(
                              fontWeight: FontWeight.w600,
                              fontSize: 12,
                              color: field.moistureStatus == 'LOW'
                                  ? Colors.red
                                : AppTheme.primaryBlue,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),

          // Interactive zone map
          const Text(
            'Interactive Zone Map',
            style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
          ),
          const SizedBox(height: 4),
          const Text(
            'Tap a zone below to inspect its detailed parameters.',
            style: TextStyle(fontSize: 12, color: Colors.black54),
          ),
          const SizedBox(height: 12),
          InteractiveZoneMap(
            zones: field.zones,
            onZoneSelected: (zone) {
              setState(() {
                _selectedZone = zone;
              });
            },
          ),
          const SizedBox(height: 16),

          // Selected zone details panel
          if (_selectedZone != null) ...[
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: Colors.grey.shade200),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        _selectedZone!.name,
                        style: const TextStyle(
                          fontWeight: FontWeight.bold,
                          fontSize: 17,
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 4,
                        ),
                        decoration: BoxDecoration(
                          color: _selectedZone!.status == 'Healthy'
                              ? Colors.blue.shade50
                              : Colors.red.shade50,
                          borderRadius: BorderRadius.circular(6),
                        ),
                        child: Text(
                          _selectedZone!.status.toUpperCase(),
                          style: TextStyle(
                            color: _selectedZone!.status == 'Healthy'
                                ? Colors.blue.shade800
                                : Colors.red.shade800,
                            fontWeight: FontWeight.bold,
                            fontSize: 11,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Moisture: ${_selectedZone!.moisture.toStringAsFixed(0)}%  |  Temperature: ${_selectedZone!.temperature.toStringAsFixed(0)}°C',
                    style: const TextStyle(
                      fontWeight: FontWeight.w600,
                      fontSize: 13,
                    ),
                  ),
                  const Divider(height: 20),
                  Text(
                    'AI Finding: ${_selectedZone!.aiExplanation}',
                    style: TextStyle(
                        color: Colors.grey.shade800,
                        height: 1.3,
                      fontSize: 13,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Recommendation: ${_selectedZone!.recommendation}',
                    style: const TextStyle(
                        fontWeight: FontWeight.bold,
                        fontSize: 13,
                      color: AppTheme.primaryBlue,
                    ),
                  ),
                  const SizedBox(height: 16),
                  Row(
                    children: [
                      Expanded(
                        child: OutlinedButton(
                          onPressed: () =>
                              _showWhyModal(context, _selectedZone!),
                          child: const Text('WHY?'),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: ElevatedButton(
                          onPressed: () => _showRecordActionModal(
                            context,
                            appState,
                            field,
                            _selectedZone!,
                          ),
                          style: ElevatedButton.styleFrom(
                            backgroundColor: AppTheme.primaryBlue,
                          ),
                          child: const Text(
                            'RECORD ACTION',
                            style: TextStyle(color: Colors.white, fontSize: 12),
                          ),
                        ),
                        ),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),
          ],

          // Before -> Action -> After visual feedback loop
          if (feedbackAction.id.isNotEmpty) ...[
            const Text(
              'Measured Outcome Feed',
              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
            ),
            const SizedBox(height: 8),
            BeforeAfterCard(
              title: feedbackAction.title,
              zoneName: feedbackAction.zoneName,
              date: feedbackAction.date,
              beforeState: feedbackAction.beforeState,
              actionTaken: feedbackAction.title,
              afterState: feedbackAction.afterState,
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildSensorsTab(BuildContext context, CropField field) {
    return ListView.builder(
      padding: const EdgeInsets.all(16),
      itemCount: field.sensors.length,
      itemBuilder: (context, idx) {
        final sensor = field.sensors[idx];
        return Card(
          elevation: 0,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16),
            side: BorderSide(color: Colors.grey.shade200),
          ),
          margin: const EdgeInsets.only(bottom: 16),
          child: Padding(
            padding: const EdgeInsets.all(16.0),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      sensor.sensorName,
                      style: const TextStyle(
                        fontWeight: FontWeight.bold,
                        fontSize: 16,
                      ),
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 8,
                        vertical: 4,
                      ),
                      decoration: BoxDecoration(
                        color: sensor.status == 'NORMAL'
                            ? Colors.blue.shade50
                            : Colors.red.shade50,
                        borderRadius: BorderRadius.circular(6),
                      ),
                      child: Text(
                        sensor.status,
                        style: TextStyle(
                          color: sensor.status == 'NORMAL'
                              ? Colors.blue.shade800
                              : Colors.red.shade800,
                          fontWeight: FontWeight.bold,
                          fontSize: 11,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Text(
                  '${sensor.currentValue}${sensor.unit}',
                  style: const TextStyle(
                    fontSize: 32,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                Text(
                  'Normal range: ${sensor.minNormal} - ${sensor.maxNormal}${sensor.unit}',
                  style: TextStyle(color: Colors.grey.shade600, fontSize: 12),
                ),
                const SizedBox(height: 16),
                CustomTrendChart(
                  values: sensor.history,
                  labels: List.generate(
                    sensor.history.length,
                    (i) => 'T-${sensor.history.length - 1 - i}',
                  ),
                  title: '${sensor.sensorName} Trend Chart',
                  lineColor: sensor.status == 'NORMAL'
                      ? AppTheme.primaryBlue
                      : Colors.red,
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildActionsTab(
    BuildContext context,
    AppState appState,
    CropField field,
    List<ActionEntry> actions,
  ) {
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.all(16.0),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text(
                'Logged Actions History',
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
              ),
              ElevatedButton.icon(
                icon: const Icon(Icons.add, size: 16, color: Colors.white),
                label: const Text(
                  'Log Action',
                  style: TextStyle(color: Colors.white, fontSize: 12),
                ),
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppTheme.primaryBlue,
                ),
                onPressed: () {
                  if (field.zones.isNotEmpty) {
                    _showRecordActionModal(
                      context,
                      appState,
                      field,
                      field.zones.first,
                    );
                  }
                },
              ),
            ],
          ),
        ),
        Expanded(
          child: actions.isEmpty
              ? const Center(child: Text('No actions recorded yet.'))
              : ListView.builder(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  itemCount: actions.length,
                  itemBuilder: (context, idx) {
                    final act = actions[idx];
                    return Card(
                      elevation: 0,
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12),
                        side: BorderSide(color: Colors.grey.shade200),
                      ),
                      margin: const EdgeInsets.only(bottom: 12),
                      child: ListTile(
                        leading: CircleAvatar(
                          backgroundColor: Colors.blue.shade50,
                          child: Icon(Icons.check, color: Colors.blue.shade800),
                        ),
                        title: Text(
                          act.title,
                          style: const TextStyle(fontWeight: FontWeight.bold),
                        ),
                        subtitle: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Zone: ${act.zoneName}  |  Date: ${act.date}',
                              style: const TextStyle(fontSize: 11),
                            ),
                            if (act.notes.isNotEmpty) ...[
                              const SizedBox(height: 4),
                              Text(
                                act.notes,
                                  style: TextStyle(
                                      fontSize: 12,
                                  color: Colors.grey.shade800,
                                ),
                              ),
                            ],
                          ],
                        ),
                        isThreeLine: act.notes.isNotEmpty,
                      ),
                    );
                  },
                ),
        ),
      ],
    );
  }

  Widget _buildScansTab(BuildContext context, List<DroneScan> scans) {
    return scans.isEmpty
        ? const Center(child: Text('No drone scans logged yet for this field.'))
        : ListView.builder(
            padding: const EdgeInsets.all(16),
            itemCount: scans.length,
            itemBuilder: (context, idx) {
              final scan = scans[idx];
              return Card(
                elevation: 0,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                  side: BorderSide(color: Colors.grey.shade200),
                ),
                margin: const EdgeInsets.only(bottom: 12),
                child: Padding(
                  padding: const EdgeInsets.all(16.0),
                  child: Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: Colors.purple.shade50,
                          shape: BoxShape.circle,
                        ),
                        child: Icon(
                          Icons.flight_takeoff,
                          color: Colors.purple.shade700,
                        ),
                      ),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              scan.scanType,
                              style: const TextStyle(
                                fontWeight: FontWeight.bold,
                                fontSize: 15,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              'Pilot: ${scan.operatorName}',
                                style: TextStyle(
                                fontSize: 12,
                                color: Colors.grey.shade600,
                              ),
                            ),
                            Text(
                              'Date: ${scan.date} @ ${scan.time}',
                                style: TextStyle(
                                fontSize: 11,
                                color: Colors.grey.shade500,
                              ),
                            ),
                          ],
                        ),
                      ),
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.end,
                        children: [
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 6,
                              vertical: 2,
                            ),
                            decoration: BoxDecoration(
                              color: Colors.blue.shade50,
                              borderRadius: BorderRadius.circular(4),
                            ),
                            child: Text(
                              scan.verificationStatus,
                              style: TextStyle(
                                color: Colors.blue.shade800,
                                  fontSize: 10,
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            'Health: ${scan.healthScore}',
                              style: const TextStyle(
                              fontWeight: FontWeight.bold,
                              fontSize: 12,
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
  }

  void _showWhyModal(BuildContext context, Zone zone) {
    showModalBottomSheet(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (context) {
        return Padding(
          padding: const EdgeInsets.all(24.0),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'AI Explanation - WHY?',
                style: TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 18,
                  color: Colors.blue.shade800,
                ),
              ),
              const SizedBox(height: 16),
              Text(
                'Finding: ${zone.status}',
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  fontSize: 15,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                zone.aiExplanation,
                style: const TextStyle(fontSize: 14, height: 1.4),
              ),
              const SizedBox(height: 16),
              const Text(
                'Data Sources Correlated:',
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
              ),
              const SizedBox(height: 6),
              const Text(
                '• Drone Multispectral NIR reflection drops\n• Local moisture IoT sensor readings\n• Historical zone trend correlation',
              ),
              const SizedBox(height: 24),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  onPressed: () => Navigator.pop(context),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppTheme.primaryBlue,
                  ),
                  child: const Text(
                    'Close',
                    style: TextStyle(color: Colors.white),
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  void _showRecordActionModal(
    BuildContext context,
    AppState appState,
    CropField field,
    Zone zone,
  ) {
    _actionNotesController.text = '';

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (context) {
        return Padding(
          padding: EdgeInsets.only(
            bottom: MediaQuery.of(context).viewInsets.bottom,
            top: 24,
            left: 24,
            right: 24,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Record Treatment / Action',
                style: TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 18,
                  color: Colors.blue.shade800,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                'Field: ${field.name}  |  Zone: ${zone.name}',
                style: const TextStyle(color: Colors.black54),
              ),
              const SizedBox(height: 16),
              Text(
                'Recommended action: ${zone.recommendation}',
                  style: const TextStyle(
                      fontWeight: FontWeight.bold,
                      fontSize: 13,
                  color: AppTheme.primaryBlue,
                ),
              ),
              const SizedBox(height: 16),
              TextField(
                controller: _actionNotesController,
                decoration: const InputDecoration(
                  labelText:
                      'Actions/Notes taken (e.g. Applied Drip Irrigation)',
                  border: OutlineInputBorder(),
                ),
                maxLines: 2,
              ),
              const SizedBox(height: 24),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: () => Navigator.pop(context),
                      child: const Text('Cancel'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: ElevatedButton(
                      onPressed: () {
                        if (_actionNotesController.text.isNotEmpty) {
                          appState.recordAction(
                            fieldId: field.id,
                            title: _actionNotesController.text,
                            category:
                                zone.status.toLowerCase().contains('moisture')
                                ? 'Water'
                                : 'Nutrient',
                            zoneName: zone.name,
                            notes: 'Farmer action applied at zone. Simulation pipeline activated.',
                            beforeState: {
                              'Moisture':
                                  '${zone.moisture.toStringAsFixed(0)}%',
                              'Stress': zone.status.toUpperCase(),
                            },
                          );
                          Navigator.pop(context);
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(
                                content: Text(
                                'Action recorded successfully! Simulation activated.',
                              ),
                            ),
                          );
                        }
                      },
                      style: ElevatedButton.styleFrom(
                        backgroundColor: AppTheme.primaryBlue,
                      ),
                      child: const Text(
                        'Save Action',
                        style: TextStyle(color: Colors.white),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 24),
            ],
          ),
        );
      },
    );
  }
}
