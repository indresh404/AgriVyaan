import 'package:flutter/material.dart';

import '../models/farm_field.dart';
import '../services/app_state.dart';
import '../services/field_storage_service.dart';
import '../utils/app_theme.dart';
import '../widgets/field_card.dart';
import 'add_field_screen.dart';
import 'field_crops_screen.dart';
import 'field_overview_screen.dart';
import 'scans_screen.dart';

/// Lists the farmer's fields loaded from the FastAPI backend.
class FieldsScreen extends StatefulWidget {
  final List<FarmField>? fields; // legacy optional preloaded list
  final FieldStorageService? storageService; // legacy, unused

  const FieldsScreen({super.key, this.fields, this.storageService});

  @override
  State<FieldsScreen> createState() => _FieldsScreenState();

  static Future<void> showAddFieldDialog(
    BuildContext context,
    AppState appState,
  ) async {
    final currentFarmFields = appState.fields
        .map((f) => FarmField.fromCropField(f))
        .toList();
    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => AddFieldScreen(
          fields: currentFarmFields,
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
    final field = appState.fields.first;
    final crops = appState.cropsForField(field.id);
    showModalBottomSheet(
      context: context,
      builder: (ctx) => Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Record Action · ${field.name}',
              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
            ),
            const SizedBox(height: 8),
            Text(
              crops.isEmpty
                  ? 'No crops are saved for this field yet. Add a crop first.'
                  : '${crops.length} crop(s) saved for this field.',
            ),
            const SizedBox(height: 12),
            Row(
              mainAxisAlignment: MainAxisAlignment.end,
              children: [
                TextButton(
                  onPressed: () => Navigator.pop(ctx),
                  child: const Text('Close'),
                ),
                FilledButton(
                  onPressed: () {
                    Navigator.pop(ctx);
                    Navigator.push(
                      ctx,
                      MaterialPageRoute(
                        builder: (_) => FieldCropsScreen(
                          fieldId: field.id,
                          fieldName: field.name,
                        ),
                      ),
                    );
                  },
                  child: const Text('Manage Crops'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _FieldsScreenState extends State<FieldsScreen> {
  String _searchQuery = '';
  final TextEditingController _searchController = TextEditingController();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final app = AppStateProvider.maybeOf(context);
      if (app != null) app.refreshFields();
    });
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  List<FarmField> _fieldsFor(AppState appState) {
    if (appState.fields.isNotEmpty) {
      return appState.fields.map((f) => FarmField.fromCropField(f)).toList();
    }
    if (widget.fields != null && widget.fields!.isNotEmpty) {
      return List<FarmField>.from(widget.fields!);
    }
    return const [];
  }

  List<FarmField> _filterFields(List<FarmField> allFields) {
    if (_searchQuery.isEmpty) return allFields;
    final q = _searchQuery.toLowerCase();
    return allFields
        .where(
          (f) =>
              f.name.toLowerCase().contains(q) ||
              f.crop.toLowerCase().contains(q) ||
              f.location.toLowerCase().contains(q),
        )
        .toList();
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    final allFields = _fieldsFor(appState);
    final filtered = _filterFields(allFields);
    final loading = appState.isLoadingFields && allFields.isEmpty;
    final error = appState.fieldsError;
    final totalHa = appState.fields.fold<double>(0, (sum, f) => sum + f.area);

    return Scaffold(
      backgroundColor: AppTheme.scaffoldBackground,
      appBar: AppBar(
        title: const Text('My Fields'),
        backgroundColor: Colors.white,
        foregroundColor: AppTheme.textPrimary,
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 6),
            child: OutlinedButton.icon(
              onPressed: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => const ScansScreen()),
                );
              },
              icon: const Icon(Icons.flight_takeoff_rounded, size: 18),
              label: const Text('Book Drone'),
              style: OutlinedButton.styleFrom(
                foregroundColor: AppTheme.primaryBlue,
                side: const BorderSide(color: AppTheme.primaryBlue),
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 10),
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.only(right: 8),
            child: ElevatedButton.icon(
              onPressed: () => FieldsScreen.showAddFieldDialog(context, appState),
              icon: const Icon(Icons.add, size: 20),
              label: const Text('Add Field'),
              style: ElevatedButton.styleFrom(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
              ),
            ),
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
              child: TextField(
                controller: _searchController,
                onChanged: (v) => setState(() => _searchQuery = v),
                decoration: InputDecoration(
                  hintText: 'Search fields by name, crop, or location...',
                  prefixIcon: const Icon(Icons.search, color: AppTheme.textLight),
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
            if (!loading && error != null && allFields.isNotEmpty)
              Container(
                width: double.infinity,
                margin: const EdgeInsets.fromLTRB(16, 6, 16, 0),
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: Colors.orange.shade50,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Text(
                  'Showing saved fields. Refresh failed: $error',
                  style: TextStyle(color: Colors.orange.shade900, fontSize: 12.5),
                ),
              ),
            if (!loading && allFields.isNotEmpty)
              Padding(
                padding: const EdgeInsets.fromLTRB(18, 8, 18, 0),
                child: Row(
                  children: [
                    Text(
                      '${allFields.length} field${allFields.length == 1 ? '' : 's'}'
                      ' · ${totalHa.toStringAsFixed(2)} ha',
                      style: const TextStyle(
                        color: AppTheme.textSecondary,
                        fontWeight: FontWeight.w600,
                        fontSize: 12.5,
                      ),
                    ),
                  ],
                ),
              ),
            Expanded(
              child: loading
                  ? const Center(
                      child: CircularProgressIndicator(color: AppTheme.primaryBlue),
                    )
                  : RefreshIndicator(
                      color: AppTheme.primaryBlue,
                      onRefresh: () => appState.refreshFields(),
                      child: filtered.isEmpty
                          ? ListView(
                              physics: const AlwaysScrollableScrollPhysics(),
                              children: [
                                SizedBox(
                                  height: MediaQuery.of(context).size.height * 0.55,
                                  child: _searchQuery.isNotEmpty
                                      ? _buildNoMatch()
                                      : _buildEmptyState(appState, error),
                                ),
                              ],
                            )
                          : ListView(
                              padding: const EdgeInsets.only(top: 8, bottom: 120),
                              children: [
                                ...filtered.map(
                                  (field) => FieldCard(
                                    field: field,
                                    onTap: () => _openField(field, appState),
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

  Widget _buildNoMatch() {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.search_off_rounded, size: 64, color: AppTheme.textLight),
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

  Widget _buildFieldReportsSection(List<FarmField> fields, AppState appState) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 20, 16, 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Field Crops & Reports',
            style: TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w800,
              color: Color(0xFF12325B),
            ),
          ),
          const SizedBox(height: 4),
          const Text(
            'Open a field to manage crops and soil reports.',
            style: TextStyle(color: AppTheme.textLight, fontSize: 13),
          ),
          const SizedBox(height: 12),
          ...fields.map((field) {
            final cards = appState.getCardsForField(field.id);
            final crops = appState.cropsForField(field.id);
            final parts = <String>[
              field.crop == 'Not set' ? 'Crop not set' : field.crop,
              '${field.area.toStringAsFixed(2)} ha',
              if (crops.isNotEmpty) '${crops.length} crop record(s)',
              if (cards.isNotEmpty)
                '${cards.length} soil report(s)',
            ];
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
              child: ListTile(
                leading: Container(
                  width: 42,
                  height: 42,
                  decoration: BoxDecoration(
                    color: AppTheme.primaryBlue.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: const Icon(Icons.grass_outlined, color: AppTheme.primaryBlue),
                ),
                title: Text(
                  field.name,
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF12325B),
                  ),
                ),
                subtitle: Text(
                  parts.join(' · '),
                  style: const TextStyle(color: AppTheme.textLight),
                ),
                trailing: const Icon(Icons.chevron_right_rounded, color: AppTheme.textLight),
                onTap: () {
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => FieldCropsScreen(
                        fieldId: field.id,
                        fieldName: field.name,
                      ),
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

  Widget _buildEmptyState(AppState appState, String? error) {
    if (error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.cloud_off_rounded, size: 56, color: AppTheme.textLight),
              const SizedBox(height: 12),
              const Text(
                'Could not load fields',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 6),
              Text(
                error,
                textAlign: TextAlign.center,
                style: const TextStyle(color: AppTheme.textSecondary, fontSize: 13),
              ),
              const SizedBox(height: 14),
              OutlinedButton.icon(
                onPressed: () => appState.refreshFields(),
                icon: const Icon(Icons.refresh),
                label: const Text('Retry'),
              ),
            ],
          ),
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
            child: const Icon(Icons.landscape_outlined, size: 44, color: AppTheme.primaryBlue),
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
              'Add your first field to record crops, upload soil reports and get suggestions.',
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 14, color: AppTheme.textSecondary, height: 1.5),
            ),
          ),
          const SizedBox(height: 20),
          ElevatedButton.icon(
            onPressed: () => FieldsScreen.showAddFieldDialog(context, appState),
            icon: const Icon(Icons.add),
            label: const Text('Add Your First Field'),
          ),
        ],
      ),
    );
  }

  void _openField(FarmField field, AppState appState) {
    final matches = appState.fields.where((f) => f.id == field.id);
    final source = matches.isNotEmpty
        ? FarmField.fromCropField(matches.first)
        : field;
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => FieldOverviewScreen(
          field: source,
          fields: _fieldsFor(appState),
          storageService: widget.storageService,
        ),
      ),
    );
  }
}
