import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/models.dart';
import '../models/soil_health_card.dart';
import '../services/app_state.dart';
import '../services/localization.dart';
import 'soil_health_card_detail_screen.dart';
import 'soil_health_card_upload_screen.dart';

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    final profile = appState.currentProfile;
    final recentCards =
        appState.soilHealthCards.values.expand((cards) => cards).toList()
          ..sort((a, b) => b.uploadDate.compareTo(a.uploadDate));
    final recentCard = recentCards.isEmpty ? null : recentCards.first;

    return Scaffold(
      backgroundColor: const Color(0xFFF5F8FC),
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF12325B),
        elevation: 0,
        centerTitle: false,
        title: const Text(
          'Your Account',
          style: TextStyle(
            fontWeight: FontWeight.w800,
            fontSize: 20,
            color: Color(0xFF12325B),
          ),
        ),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Profile Card
            _buildProfileCard(profile),
            const SizedBox(height: 14),

            // Farm Summary Stats
            _buildFarmStatsRow(appState, recentCards.length),
            const SizedBox(height: 16),

            _buildRecentSoilCard(context, appState, recentCard),
            const SizedBox(height: 16),

            // Language Selector Card
            _buildLanguageCard(appState),
            const SizedBox(height: 16),

            // Logout Button
            _buildLogoutButton(appState),
          ],
        ),
      ),
    );
  }

  Widget _buildFarmStatsRow(AppState appState, int reportCount) {
    final totalAcres = appState.fields.fold<double>(
      0,
      (sum, field) => sum + field.area,
    );
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.blueGrey.shade100),
      ),
      color: Colors.white,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 8),
        child: Row(
          children: [
            _buildStatItem(
              Icons.landscape_rounded,
              '${appState.fields.length}',
              'Fields',
            ),
            _buildStatDivider(),
            _buildStatItem(
              Icons.description_outlined,
              '$reportCount',
              'Soil Reports',
            ),
            _buildStatDivider(),
            _buildStatItem(
              Icons.straighten_rounded,
              totalAcres.toStringAsFixed(1),
              'Total Acres',
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildStatDivider() {
    return Container(width: 1, height: 32, color: Colors.blueGrey.shade100);
  }

  Widget _buildStatItem(IconData icon, String value, String label) {
    return Expanded(
      child: Column(
        children: [
          Icon(icon, size: 20, color: const Color(0xFF0A66FF)),
          const SizedBox(height: 4),
          Text(
            value,
            style: const TextStyle(
              fontSize: 17,
              fontWeight: FontWeight.w800,
              color: Color(0xFF12325B),
            ),
          ),
          Text(
            label,
            style: TextStyle(
              fontSize: 11.5,
              color: Colors.blueGrey.shade600,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildRecentSoilCard(
    BuildContext context,
    AppState appState,
    SoilHealthCard? card,
  ) {
    if (appState.isLoadingAuth) {
      return const Card(
        child: Padding(
          padding: EdgeInsets.all(16),
          child: Row(
            children: [
              SizedBox(
                width: 18,
                height: 18,
                child: CircularProgressIndicator(strokeWidth: 2),
              ),
              SizedBox(width: 12),
              Text('Loading your latest soil report...'),
            ],
          ),
        ),
      );
    }

    final matchingFields = card == null
        ? <CropField>[]
        : appState.fields.where((item) => item.id == card.fieldId).toList();
    final field = matchingFields.isEmpty ? null : matchingFields.first;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Row(
              children: [
                Icon(Icons.science_outlined, color: Colors.blue, size: 22),
                SizedBox(width: 8),
                Text(
                  'Recent Soil Health Card',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                ),
              ],
            ),
            const SizedBox(height: 10),
            if (card != null) ...[
              Text(
                field?.name ?? 'Field report',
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
                        fieldName: field?.name ?? 'Field',
                      ),
                    ),
                  ),
                  icon: const Icon(Icons.open_in_new_rounded, size: 17),
                  label: const Text('View record'),
                ),
              ),
            ] else if (appState.fields.isNotEmpty) ...[
              const Text('No soil reports have been uploaded yet.'),
              const SizedBox(height: 8),
              Align(
                alignment: Alignment.centerRight,
                child: TextButton.icon(
                  onPressed: () {
                    final firstField = appState.fields.first;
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

  // Profile Card
  Widget _buildProfileCard(FarmerProfile? profile) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.shade200),
      ),
      child: Padding(
        padding: const EdgeInsets.all(20.0),
        child: Row(
          children: [
            CircleAvatar(
              radius: 32,
              backgroundColor: Colors.blue.shade50,
              child: Icon(Icons.person, color: Colors.blue.shade800, size: 36),
            ),
            const SizedBox(width: 16),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    profile?.name ?? 'Farmer Rajesh',
                    style: const TextStyle(
                      fontWeight: FontWeight.bold,
                      fontSize: 18,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    'Join AGRI-VYAAN Community',
                    style: TextStyle(
                      color: Colors.blue.shade700,
                      fontSize: 13,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    profile?.phone ?? '9876543210',
                    style: TextStyle(color: Colors.grey.shade600, fontSize: 13),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    profile?.location ?? 'Location not set',
                    style: TextStyle(color: Colors.grey.shade600, fontSize: 12),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '${profile?.farmArea ?? 0} ${profile?.areaUnit ?? ''} · ${profile?.mainCrop ?? 'Crop not set'}',
                    style: TextStyle(color: Colors.grey.shade600, fontSize: 12),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  if (profile?.email.isNotEmpty == true) ...[
                    const SizedBox(height: 4),
                    Text(
                      profile!.email,
                      style: TextStyle(
                        color: Colors.grey.shade600,
                        fontSize: 12,
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ],
                ],
              ),
            ),
            Icon(
              Icons.arrow_forward_ios,
              size: 14,
              color: Colors.grey.shade400,
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildLanguageCard(AppState appState) {
    const languages = [
      {'code': 'en', 'label': 'English'},
      {'code': 'hi', 'label': 'हिन्दी (Hindi)'},
      {'code': 'mr', 'label': 'मराठी (Marathi)'},
      {'code': 'gu', 'label': 'ગુજરાતી (Gujarati)'},
      {'code': 'pa', 'label': 'ਪੰਜਾਬੀ (Punjabi)'},
      {'code': 'ta', 'label': 'தமிழ் (Tamil)'},
      {'code': 'te', 'label': 'తెలుగు (Telugu)'},
      {'code': 'kn', 'label': 'ಕನ್ನಡ (Kannada)'},
    ];
    final currentCode = AppLocalizations.normalizeLanguageCode(
      appState.currentLanguage,
    );

    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.shade200),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.translate_rounded, color: Colors.blue, size: 22),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    appState.translate('choose_language'),
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            DropdownButtonFormField<String>(
              initialValue: languages.any((l) => l['code'] == currentCode)
                  ? currentCode
                  : 'en',
              isExpanded: true,
              decoration: InputDecoration(
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 10,
                ),
              ),
              items: languages
                  .map(
                    (lang) => DropdownMenuItem<String>(
                      value: lang['code'],
                      child: Text(
                        lang['label']!,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                  )
                  .toList(),
              onChanged: (code) {
                if (code != null) {
                  appState.setLanguage(code);
                }
              },
            ),
          ],
        ),
      ),
    );
  }

  // Logout Button
  Widget _buildLogoutButton(AppState appState) {
    return SizedBox(
      width: double.infinity,
      height: 50,
      child: OutlinedButton.icon(
        icon: const Icon(Icons.logout, size: 20),
        label: Text(
          appState.translate('logout_session'),
          style: const TextStyle(fontWeight: FontWeight.w600),
        ),
        onPressed: appState.logout,
        style: OutlinedButton.styleFrom(
          foregroundColor: Colors.red,
          side: const BorderSide(color: Colors.red),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
        ),
      ),
    );
  }

}
