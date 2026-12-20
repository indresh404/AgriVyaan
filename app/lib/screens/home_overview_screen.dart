import 'package:flutter/material.dart';

import '../models/farm_field.dart';
import '../services/app_state.dart';
import '../utils/app_theme.dart';
import 'add_field_screen.dart';
import 'crop_form_screen.dart';
import 'drone_dashboard_screen.dart';
import 'scans_screen.dart';
import 'soil_health_card_upload_screen.dart';

/// Honest Home tab backed only by data loaded from the backend.
class HomeOverviewScreen extends StatefulWidget {
  final void Function(int tabIndex) onSelectTab;
  final void Function(String fieldId) onOpenField;

  const HomeOverviewScreen({
    super.key,
    required this.onSelectTab,
    required this.onOpenField,
  });

  @override
  State<HomeOverviewScreen> createState() => _HomeOverviewScreenState();
}

class _HomeOverviewScreenState extends State<HomeOverviewScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final app = AppStateProvider.maybeOf(context);
      if (app != null && app.fields.isEmpty && app.fieldsError == null) {
        app.refreshFields();
      }
    });
  }

  Future<void> _refresh() async {
    final app = AppStateProvider.of(context);
    await app.refreshAll();
  }

  void _addField() {
    final app = AppStateProvider.of(context);
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => AddFieldScreen(
          fields: app.fields.map(FarmField.fromCropField).toList(),
          defaultFid: app.currentFid,
          defaultUserName: app.currentProfile?.name ?? 'Farmer',
        ),
      ),
    );
  }

  void _addCrop() {
    final app = AppStateProvider.of(context);
    if (app.fields.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Add a field first, then add a crop to it.')),
      );
      widget.onSelectTab(1);
      return;
    }
    Navigator.push(
      context,
      MaterialPageRoute(builder: (_) => const CropFormScreen()),
    );
  }

  void _uploadSoil() {
    final app = AppStateProvider.of(context);
    if (app.fields.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Add a field first before uploading a soil health card.')),
      );
      widget.onSelectTab(1);
      return;
    }
    final field = app.fields.first;
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => SoilHealthCardUploadScreen(
          fieldId: field.id,
          fieldName: field.name,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final app = AppStateProvider.of(context);
    final profile = app.currentProfile;
    final fields = app.fields;
    final openSuggestions = app.suggestions.where((s) => s.status == 'open').length;
    final soilReports = app.soilHealthCards.values.fold<int>(0, (sum, l) => sum + l.length);
    final totalHa = fields.fold<double>(0, (sum, f) => sum + f.area);

    return Scaffold(
      backgroundColor: AppTheme.scaffoldBackground,
      body: SafeArea(
        bottom: false,
        child: RefreshIndicator(
          onRefresh: _refresh,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 120),
            children: [
              Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Hello, ${profile?.name ?? 'Farmer'}',
                          style: const TextStyle(
                            fontSize: 22,
                            fontWeight: FontWeight.w800,
                            color: AppTheme.textPrimary,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          profile?.location.isNotEmpty == true
                              ? profile!.location
                              : 'Farm overview',
                          style: const TextStyle(color: AppTheme.textSecondary),
                        ),
                      ],
                    ),
                  ),
                  CircleAvatar(
                    radius: 22,
                    backgroundColor: AppTheme.primaryBlueSurface,
                    child: IconButton(
                      tooltip: 'Profile',
                      icon: const Icon(Icons.person_outline, color: AppTheme.primaryBlue),
                      onPressed: () => widget.onSelectTab(4),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              if (app.fieldsError != null)
                _banner(
                  icon: Icons.cloud_off_rounded,
                  color: Colors.red.shade700,
                  text: 'Could not load fields: ${app.fieldsError}',
                  actionLabel: 'Retry',
                  onAction: () => app.refreshFields(),
                ),
              if (app.cropsError != null && app.fieldsError == null)
                _banner(
                  icon: Icons.info_outline,
                  color: Colors.orange.shade800,
                  text: 'Crops unavailable: ${app.cropsError}',
                ),
              if (app.suggestionsError != null && app.fieldsError == null)
                _banner(
                  icon: Icons.info_outline,
                  color: Colors.orange.shade800,
                  text: 'Suggestions unavailable: ${app.suggestionsError}',
                ),

              // Summary stats from real backend data
              Row(
                children: [
                  Expanded(child: _statCard(Icons.landscape_outlined, '${fields.length}', 'Fields')),
                  const SizedBox(width: 10),
                  Expanded(child: _statCard(Icons.square_foot, totalHa.toStringAsFixed(1), 'Hectares')),
                ],
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(child: _statCard(Icons.grass_outlined, '${app.crops.length}', 'Crops')),
                  const SizedBox(width: 10),
                  Expanded(child: _statCard(Icons.lightbulb_outline, '$openSuggestions', 'Open tips')),
                ],
              ),
              if (app.soilError != null)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    'Soil reports unavailable: ${app.soilError}',
                    style: TextStyle(color: Colors.orange.shade800, fontSize: 12),
                  ),
                )
              else if (soilReports > 0)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    '$soilReports soil report${soilReports == 1 ? '' : 's'} saved',
                    style: const TextStyle(color: AppTheme.textSecondary, fontSize: 12.5),
                  ),
                ),

              const SizedBox(height: 20),
              const Text(
                'Quick actions',
                style: TextStyle(fontWeight: FontWeight.w800, fontSize: 16),
              ),
              const SizedBox(height: 10),
              Wrap(
                spacing: 10,
                runSpacing: 10,
                children: [
                  _actionChip(Icons.add_location_alt_outlined, 'Add Field', _addField),
                  _actionChip(Icons.grass_outlined, 'Add Crop', _addCrop),
                  _actionChip(Icons.science_outlined, 'Upload Soil Card', _uploadSoil),
                  _actionChip(
                    Icons.mic_none_rounded,
                    'Voice AI',
                    () => widget.onSelectTab(2),
                  ),
                  _actionChip(
                    Icons.lightbulb_outline,
                    'Suggestions',
                    () => widget.onSelectTab(3),
                  ),
                  _actionChip(
                    Icons.flight_takeoff_rounded,
                    'Book Drone Scan',
                    () {
                      if (fields.isEmpty) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text('Add a field first to book a scan.')),
                        );
                        return;
                      }
                      ScansScreen.showRequestScanModal(context, app);
                    },
                  ),
                  _actionChip(
                    Icons.science_outlined,
                    'Drone Dashboard',
                    () => Navigator.push(
                      context,
                      MaterialPageRoute(builder: (_) => const DroneDashboardScreen()),
                    ),
                  ),
                ],
              ),

              const SizedBox(height: 22),
              Row(
                children: [
                  const Expanded(
                    child: Text(
                      'My Fields',
                      style: TextStyle(fontWeight: FontWeight.w800, fontSize: 16),
                    ),
                  ),
                  TextButton(
                    onPressed: () => widget.onSelectTab(1),
                    child: const Text('View all'),
                  ),
                ],
              ),
              if (app.isLoadingFields && fields.isEmpty)
                const Padding(
                  padding: EdgeInsets.all(24),
                  child: Center(child: CircularProgressIndicator()),
                )
              else if (fields.isEmpty)
                Container(
                  padding: const EdgeInsets.all(18),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: AppTheme.border),
                  ),
                  child: Column(
                    children: [
                      const Icon(Icons.landscape_outlined, size: 40, color: AppTheme.textLight),
                      const SizedBox(height: 8),
                      const Text(
                        'No fields saved yet',
                        style: TextStyle(fontWeight: FontWeight.w700),
                      ),
                      const SizedBox(height: 4),
                      const Text(
                        'Add your first field to record crops, soil reports and get suggestions.',
                        textAlign: TextAlign.center,
                        style: TextStyle(color: AppTheme.textSecondary, fontSize: 13),
                      ),
                      const SizedBox(height: 12),
                      ElevatedButton.icon(
                        onPressed: _addField,
                        icon: const Icon(Icons.add),
                        label: const Text('Add Field'),
                      ),
                    ],
                  ),
                )
              else
                ...fields.take(4).map(
                      (f) => Card(
                        margin: const EdgeInsets.only(bottom: 8),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                        child: ListTile(
                          leading: const Icon(Icons.landscape, color: AppTheme.primaryBlue),
                          title: Text(f.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                          subtitle: Text(
                            '${f.crop == 'Not set' ? 'Crop not set' : f.crop} · ${f.area.toStringAsFixed(2)} ha',
                          ),
                          trailing: const Icon(Icons.chevron_right),
                          onTap: () => widget.onOpenField(f.id),
                        ),
                      ),
                    ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _banner({
    required IconData icon,
    required Color color,
    required String text,
    String? actionLabel,
    VoidCallback? onAction,
  }) {
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        children: [
          Icon(icon, color: color, size: 18),
          const SizedBox(width: 8),
          Expanded(child: Text(text, style: TextStyle(color: color, fontSize: 12.5))),
          if (actionLabel != null && onAction != null)
            TextButton(onPressed: onAction, child: Text(actionLabel)),
        ],
      ),
    );
  }

  Widget _statCard(IconData icon, String value, String label) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: AppTheme.border),
      ),
      child: Row(
        children: [
          Icon(icon, color: AppTheme.primaryBlue),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  value,
                  style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800),
                ),
                Text(
                  label,
                  style: const TextStyle(fontSize: 12, color: AppTheme.textSecondary),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _actionChip(IconData icon, String label, VoidCallback onTap) {
    return ActionChip(
      avatar: Icon(icon, size: 18, color: AppTheme.primaryBlue),
      label: Text(label),
      backgroundColor: AppTheme.primaryBlueSurface,
      onPressed: onTap,
    );
  }
}
