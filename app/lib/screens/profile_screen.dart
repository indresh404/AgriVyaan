import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../core/config/app_config.dart';
import '../models/models.dart';
import '../models/soil_health_card.dart';
import '../services/api_service.dart';
import '../services/app_state.dart';
import 'drone_dashboard_screen.dart';
import 'library_screen.dart';
import 'soil_health_card_detail_screen.dart';
import 'soil_health_card_upload_screen.dart';
import 'tools_screen.dart';
import 'weather_screen.dart';

class ProfileScreen extends StatefulWidget {
  const ProfileScreen({super.key});

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final app = AppStateProvider.maybeOf(context);
      if (app != null && app.health == null && !app.isLoadingHealth) {
        app.refreshDiagnostics();
      }
    });
  }

  Future<void> _editProfile(FarmerProfile profile) async {
    final app = AppStateProvider.of(context);
    final nameCtrl = TextEditingController(text: profile.name);
    final locationCtrl = TextEditingController(text: profile.location);
    final saved = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Edit Profile'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: nameCtrl,
              decoration: const InputDecoration(labelText: 'Name'),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: locationCtrl,
              decoration: const InputDecoration(
                labelText: 'Village, District, State',
                hintText: 'e.g. Wardha, Wardha, Maharashtra',
              ),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Save')),
        ],
      ),
    );
    if (saved != true) return;
    final name = nameCtrl.text.trim();
    if (name.isEmpty) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Name cannot be empty.')),
        );
      }
      return;
    }
    try {
      await app.updateProfile(
        profile.copyWith(
          name: name,
          location: locationCtrl.text.trim(),
        ),
      );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Profile updated.')),
        );
      }
    } catch (e) {
      final msg = e is ApiException ? e.message : e.toString().replaceFirst('Exception: ', '');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not update profile: $msg')),
        );
      }
    }
  }

  Future<void> _logout() async {
    final app = AppStateProvider.of(context);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Logout?'),
        content: const Text('You will need to sign in again to access your saved farm data.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Logout')),
        ],
      ),
    );
    if (ok == true) {
      await app.logout();
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppStateProvider.of(context);
    final profile = app.currentProfile;
    final recentCards =
        app.soilHealthCards.values.expand((cards) => cards).toList()
          ..sort((a, b) => b.uploadDate.compareTo(a.uploadDate));
    final recentCard = recentCards.isEmpty ? null : recentCards.first;
    final totalHa = app.fields.fold<double>(0, (sum, f) => sum + f.area);

    return Scaffold(
      backgroundColor: const Color(0xFFF5F8FC),
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF12325B),
        elevation: 0,
        title: const Text(
          'Profile',
          style: TextStyle(fontWeight: FontWeight.w800, fontSize: 20),
        ),
      ),
      body: SafeArea(
        bottom: false,
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 120),
          children: [
            _profileCard(profile, app.currentRole),
            const SizedBox(height: 14),
            _statsCard(app, recentCards.length, totalHa),
            const SizedBox(height: 16),
            _sectionTitle('Backend & Database'),
            const SizedBox(height: 8),
            _diagnosticsCard(app),
            const SizedBox(height: 16),
            _sectionTitle('Recent Soil Health Card'),
            const SizedBox(height: 8),
            _recentSoilCard(context, app, recentCard),
            const SizedBox(height: 16),
            _sectionTitle('Settings'),
            const SizedBox(height: 8),
            _settingsCard(app, profile),
            const SizedBox(height: 16),
            _sectionTitle('Tools & Resources'),
            const SizedBox(height: 8),
            _toolsCard(context),
            const SizedBox(height: 16),
            _sectionTitle('My Data'),
            const SizedBox(height: 8),
            Card(
              elevation: 0,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Row(
                  children: [
                    const Expanded(
                      child: Text(
                        'All fields, crops, soil reports and suggestions are stored on the AgriVyaan backend.',
                        style: TextStyle(fontSize: 13, color: Color(0xFF486581)),
                      ),
                    ),
                    const SizedBox(width: 8),
                    OutlinedButton.icon(
                      onPressed: app.refreshAll,
                      icon: const Icon(Icons.refresh, size: 18),
                      label: const Text('Sync'),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 20),
            SizedBox(
              width: double.infinity,
              height: 50,
              child: OutlinedButton.icon(
                icon: const Icon(Icons.logout, size: 20),
                label: const Text('Logout', style: TextStyle(fontWeight: FontWeight.w600)),
                onPressed: _logout,
                style: OutlinedButton.styleFrom(
                  foregroundColor: Colors.red,
                  side: const BorderSide(color: Colors.red),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _sectionTitle(String text) => Text(
        text,
        style: const TextStyle(
          fontWeight: FontWeight.w800,
          fontSize: 16,
          color: Color(0xFF12325B),
        ),
      );

  Widget _profileCard(FarmerProfile? profile, String role) {
    final location = profile?.location.isNotEmpty == true
        ? profile!.location
        : 'Location not set';
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Row(
          children: [
            CircleAvatar(
              radius: 30,
              backgroundColor: Colors.blue.shade50,
              child: Icon(Icons.person, color: Colors.blue.shade800, size: 34),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    profile?.name ?? 'Farmer',
                    style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 18),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    profile?.phone.isNotEmpty == true
                        ? profile!.phone
                        : 'Phone not available',
                    style: TextStyle(color: Colors.grey.shade700, fontSize: 13),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    location,
                    style: TextStyle(color: Colors.grey.shade700, fontSize: 12.5),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Role: ${role.toLowerCase()}'
                    '${profile?.fid != null ? ' · ID ${profile!.fid}' : ''}',
                    style: TextStyle(color: Colors.grey.shade600, fontSize: 11.5),
                  ),
                ],
              ),
            ),
            IconButton(
              tooltip: 'Edit profile',
              onPressed: profile == null ? null : () => _editProfile(profile),
              icon: const Icon(Icons.edit_outlined, color: Color(0xFF0A66FF)),
            ),
          ],
        ),
      ),
    );
  }

  Widget _statsCard(AppState app, int reportCount, double totalHa) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 8),
        child: Row(
          children: [
            _statItem(Icons.landscape_rounded, '${app.fields.length}', 'Fields'),
            _divider(),
            _statItem(Icons.grass_outlined, '${app.crops.length}', 'Crops'),
            _divider(),
            _statItem(Icons.description_outlined, '$reportCount', 'Soil Reports'),
            _divider(),
            _statItem(Icons.straighten_rounded, totalHa.toStringAsFixed(1), 'Total Ha'),
          ],
        ),
      ),
    );
  }

  Widget _divider() => Container(width: 1, height: 32, color: Colors.blueGrey.shade100);

  Widget _statItem(IconData icon, String value, String label) {
    return Expanded(
      child: Column(
        children: [
          Icon(icon, size: 20, color: const Color(0xFF0A66FF)),
          const SizedBox(height: 4),
          Text(value, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800)),
          Text(
            label,
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 10.5, color: Colors.blueGrey.shade600, fontWeight: FontWeight.w600),
          ),
        ],
      ),
    );
  }

  Widget _diagnosticsCard(AppState app) {
    final health = app.health;
    final db = app.dbHealth;
    final config = app.configHealth;
    final pending = db?['migrations_pending'];
    final pendingList = pending is List ? pending.join(', ') : null;

    Widget row(String label, String value, {Color? color}) => Padding(
          padding: const EdgeInsets.symmetric(vertical: 3),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SizedBox(
                width: 126,
                child: Text(label, style: const TextStyle(fontSize: 12.5, color: Color(0xFF627D98))),
              ),
              Expanded(
                child: Text(
                  value,
                  style: TextStyle(
                    fontSize: 12.5,
                    fontWeight: FontWeight.w600,
                    color: color,
                  ),
                ),
              ),
            ],
          ),
        );

    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Connection status',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
                if (app.isLoadingHealth)
                  const SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                else
                  TextButton.icon(
                    onPressed: app.refreshDiagnostics,
                    icon: const Icon(Icons.refresh, size: 17),
                    label: const Text('Refresh'),
                  ),
              ],
            ),
            row('Backend URL', AppConfig.backendUrl),
            if (app.healthError != null)
              row('Status', app.healthError!, color: Colors.red.shade700)
            else if (health != null)
              row(
                'Backend',
                (health['status'] ?? 'reachable').toString(),
                color: Colors.green.shade700,
              )
            else
              row('Backend', 'Tap Refresh to check', color: Colors.orange.shade800),
            if (db != null)
              row(
                'Database',
                '${db['status'] ?? 'unknown'} / ${db['database'] ?? 'unknown'}',
                color: (db['database'] == 'connected' || db['database'] == true)
                    ? Colors.green.shade700
                    : Colors.red.shade700,
              ),
            if (db?['message'] != null)
              row('DB message', db!['message'].toString(), color: Colors.red.shade700),
            if (pendingList != null && pendingList.isNotEmpty)
              row('Pending migrations', pendingList, color: Colors.orange.shade800),
            if (config != null) ...[
              row('Environment', '${config['env'] ?? config['environment'] ?? 'unknown'}'),
              row(
                'Services',
                [
                  'db=${config['database_configured'] ?? config['supabase_configured']}',
                  'llm=${config['llm_configured']}',
                  'voice=${config['sarvam_configured']}',
                ].join(', '),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _recentSoilCard(BuildContext context, AppState app, SoilHealthCard? card) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (card != null) ...[
              Text(
                app.fields
                        .where((f) => f.id == card.fieldId)
                        .map((f) => f.name)
                        .firstOrNull ??
                    'Field report',
                style: const TextStyle(fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 3),
              Text(
                'Uploaded ${DateFormat('d MMM yyyy').format(card.uploadDate)}'
                '${card.sourceFileName == null ? '' : ' · ${card.sourceFileName}'}',
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(color: Colors.grey.shade700, fontSize: 12),
              ),
              Align(
                alignment: Alignment.centerRight,
                child: TextButton.icon(
                  onPressed: () => Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => SoilHealthCardDetailScreen(
                        card: card,
                        fieldName: app.fields
                                .where((f) => f.id == card.fieldId)
                                .map((f) => f.name)
                                .firstOrNull ??
                            'Field',
                      ),
                    ),
                  ),
                  icon: const Icon(Icons.open_in_new_rounded, size: 17),
                  label: const Text('View record'),
                ),
              ),
            ] else if (app.fields.isNotEmpty) ...[
              const Text('No soil reports have been uploaded yet.'),
              Align(
                alignment: Alignment.centerRight,
                child: TextButton.icon(
                  onPressed: () {
                    final firstField = app.fields.first;
                    Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (_) => SoilHealthCardUploadScreen(
                          fieldId: firstField.id,
                          fieldName: firstField.name,
                        ),
                      ),
                    );
                  },
                  icon: const Icon(Icons.upload_file_rounded, size: 17),
                  label: const Text('Upload card'),
                ),
              ),
            ] else
              const Text('Add a field before uploading a soil report.'),
          ],
        ),
      ),
    );
  }

  Widget _settingsCard(AppState app, FarmerProfile? profile) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        child: Column(
          children: [
            ListTile(
              leading: Icon(Icons.language, color: Colors.blue.shade700, size: 22),
              title: const Text('App Language', style: TextStyle(fontWeight: FontWeight.w500)),
              trailing: DropdownButton<String>(
                value: ['en', 'hi', 'mr', 'gu', 'pa', 'kn', 'te'].contains(app.currentLanguage)
                    ? app.currentLanguage
                    : 'en',
                items: const [
                  DropdownMenuItem(value: 'en', child: Text('English')),
                  DropdownMenuItem(value: 'hi', child: Text('हिंदी')),
                  DropdownMenuItem(value: 'mr', child: Text('मराठी')),
                  DropdownMenuItem(value: 'gu', child: Text('ગુજરાતી')),
                  DropdownMenuItem(value: 'pa', child: Text('ਪੰਜਾਬੀ')),
                  DropdownMenuItem(value: 'kn', child: Text('ಕನ್ನಡ')),
                  DropdownMenuItem(value: 'te', child: Text('తెలుగు')),
                ],
                onChanged: (lang) {
                  if (lang != null) app.setLanguage(lang);
                },
                underline: const SizedBox(),
                style: const TextStyle(fontWeight: FontWeight.w600),
              ),
            ),
            const Divider(height: 1),
            ListTile(
              leading: Icon(Icons.straighten, color: Colors.blue.shade700, size: 22),
              title: const Text('Preferred Units', style: TextStyle(fontWeight: FontWeight.w500)),
              trailing: const Text(
                'HECTARES',
                style: TextStyle(fontWeight: FontWeight.bold, color: Colors.black87),
              ),
            ),
            const Divider(height: 1),
            const ListTile(
              leading: Icon(Icons.record_voice_over_outlined, color: Color(0xFF0A66FF), size: 22),
              title: Text('Voice replies', style: TextStyle(fontWeight: FontWeight.w500)),
              subtitle: Text(
                'Toggle voice replies using the speaker icon in the Voice AI tab.',
                style: TextStyle(fontSize: 12),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _toolsCard(BuildContext context) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: Column(
        children: [
          _toolTile(
            context,
            Icons.wb_sunny_outlined,
            Colors.orange,
            'Weather & Spraying Windows',
            'Open weather screen',
            const WeatherScreen(),
          ),
          const Divider(height: 1),
          _toolTile(
            context,
            Icons.calculate_outlined,
            Colors.teal,
            'Farm Calculators',
            'Fertilizer, seed, irrigation & cost calculators',
            const ToolsScreen(),
          ),
          const Divider(height: 1),
          _toolTile(
            context,
            Icons.library_books_outlined,
            Colors.indigo,
            'Agriculture Library',
            'Browse crops, pests and plant diseases',
            LibraryScreen(
              onPushScreen: (screen) => Navigator.push(
                context,
                MaterialPageRoute(builder: (_) => screen),
              ),
            ),
          ),
          const Divider(height: 1),
          _toolTile(
            context,
            Icons.flight_takeoff_rounded,
            Colors.blue,
            'Drone Dashboard',
            'View drone models and book scans',
            const DroneDashboardScreen(),
          ),
        ],
      ),
    );
  }

  Widget _toolTile(
    BuildContext context,
    IconData icon,
    Color color,
    String title,
    String subtitle,
    Widget destination,
  ) {
    return ListTile(
      leading: Icon(icon, color: color),
      title: Text(title, style: const TextStyle(fontWeight: FontWeight.w500)),
      subtitle: Text(subtitle, style: TextStyle(color: Colors.grey.shade600, fontSize: 12)),
      trailing: Icon(Icons.arrow_forward_ios, size: 14, color: Colors.grey.shade400),
      onTap: () => Navigator.push(
        context,
        MaterialPageRoute(builder: (_) => destination),
      ),
    );
  }
}
