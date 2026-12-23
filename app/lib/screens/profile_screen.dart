import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/models.dart';
import '../models/soil_health_card.dart';
import '../services/app_state.dart';
import 'soil_health_card_detail_screen.dart';
import 'soil_health_card_upload_screen.dart';
import 'weather_screen.dart';
import 'tools_screen.dart';
import 'library_screen.dart';
import 'chat_screen.dart';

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

            // Feedback Card
            _buildFeedbackCard(context),
            const SizedBox(height: 16),

            // Share Card
            _buildShareCard(context),
            const SizedBox(height: 16),

            // Farmer Tools & Resources Section
            const Text(
              'Farmer Tools & Resources',
              style: TextStyle(
                fontWeight: FontWeight.w800,
                fontSize: 16,
                color: Color(0xFF12325B),
              ),
            ),
            const SizedBox(height: 10),
            _buildToolsCard(context),

            const SizedBox(height: 20),

            // Settings Section
            const Text(
              'My Settings',
              style: TextStyle(
                fontWeight: FontWeight.w800,
                fontSize: 16,
                color: Color(0xFF12325B),
              ),
            ),
            const SizedBox(height: 10),
            _buildSettingsCard(appState, profile),
            const SizedBox(height: 20),

            // Support Section
            const Text(
              'Support',
              style: TextStyle(
                fontWeight: FontWeight.w800,
                fontSize: 16,
                color: Color(0xFF12325B),
              ),
            ),
            const SizedBox(height: 10),
            _buildSupportCard(context),

            const SizedBox(height: 12),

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

  // Feedback Card
  Widget _buildFeedbackCard(BuildContext context) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.shade200),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  Icons.feedback_outlined,
                  color: Colors.blue.shade700,
                  size: 22,
                ),
                const SizedBox(width: 10),
                const Expanded(
                  child: Text(
                    'How is your experience with AGRI-VYAAN app?',
                    style: TextStyle(fontWeight: FontWeight.w600, fontSize: 15),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Padding(
              padding: const EdgeInsets.only(left: 32.0),
              child: Text(
                "We'd love to hear your thoughts and suggestions.",
                style: TextStyle(color: Colors.grey.shade600, fontSize: 13),
              ),
            ),
            const SizedBox(height: 10),
            Padding(
              padding: const EdgeInsets.only(left: 32.0),
              child: SizedBox(
                width: double.infinity,
                child: OutlinedButton(
                  onPressed: () {
                    _showFeedbackDialog(context);
                  },
                  style: OutlinedButton.styleFrom(
                    side: BorderSide(color: Colors.blue.shade700),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8),
                    ),
                    padding: const EdgeInsets.symmetric(vertical: 10),
                  ),
                  child: Text(
                    'Give Feedback',
                    style: TextStyle(
                      color: Colors.blue.shade700,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // Share Card
  Widget _buildShareCard(BuildContext context) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.shade200),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  Icons.share_outlined,
                  color: Colors.blue.shade700,
                  size: 22,
                ),
                const SizedBox(width: 10),
                const Expanded(
                  child: Text(
                    'Grow smart together!',
                    style: TextStyle(fontWeight: FontWeight.w600, fontSize: 15),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Padding(
              padding: const EdgeInsets.only(left: 32.0),
              child: Text(
                'Share AGRI-VYAAN and help farmers solve their plant problems.',
                style: TextStyle(color: Colors.grey.shade600, fontSize: 13),
              ),
            ),
            const SizedBox(height: 10),
            Padding(
              padding: const EdgeInsets.only(left: 32.0),
              child: SizedBox(
                width: double.infinity,
                child: OutlinedButton(
                  onPressed: () {
                    _showShareDialog(context);
                  },
                  style: OutlinedButton.styleFrom(
                    side: BorderSide(color: Colors.blue.shade700),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8),
                    ),
                    padding: const EdgeInsets.symmetric(vertical: 10),
                  ),
                  child: Text(
                    'Share AGRI-VYAAN',
                    style: TextStyle(
                      color: Colors.blue.shade700,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // Tools Card
  Widget _buildToolsCard(BuildContext context) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.shade200),
      ),
      child: ListView(
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        children: [
          _buildToolTile(
            icon: Icons.wb_sunny_outlined,
            iconColor: Colors.orange,
            title: 'Weather & Spraying Windows',
            subtitle: 'Check forecasting and spray advisors',
            onTap: () => Navigator.push(
              context,
              MaterialPageRoute(builder: (_) => const WeatherScreen()),
            ),
          ),
          const Divider(height: 1),
          _buildToolTile(
            icon: Icons.calculate_outlined,
            iconColor: Colors.teal,
            title: 'Farm Calculators',
            subtitle: 'Fertilizer, seed, irrigation, & cost calculators',
            onTap: () => Navigator.push(
              context,
              MaterialPageRoute(builder: (_) => const ToolsScreen()),
            ),
          ),
          const Divider(height: 1),
          _buildToolTile(
            icon: Icons.library_books_outlined,
            iconColor: Colors.indigo,
            title: 'Agriculture Library',
            subtitle: 'Browse crops, pests, and plant diseases',
            onTap: () => Navigator.push(
              context,
              MaterialPageRoute(
                builder: (_) => LibraryScreen(
                  onPushScreen: (screen) => screen is ChatScreen
                      ? Navigator.of(context).push(
                          ChatScreen.route(
                            prefilledPrompt: screen.prefilledPrompt,
                          ),
                        )
                      : Navigator.push(
                          context,
                          MaterialPageRoute(builder: (_) => screen),
                        ),
                ),
              ),
            ),
          ),
          const Divider(height: 1),
          _buildToolTile(
            icon: Icons.chat_bubble_outline,
            iconColor: Colors.blue,
            title: 'AI Farming Assistant',
            subtitle: 'Consult with your AI companion',
            onTap: () => Navigator.of(context).push(ChatScreen.route()),
          ),
        ],
      ),
    );
  }

  Widget _buildToolTile({
    required IconData icon,
    required Color iconColor,
    required String title,
    required String subtitle,
    required VoidCallback onTap,
  }) {
    return ListTile(
      leading: Icon(icon, color: iconColor),
      title: Text(title, style: const TextStyle(fontWeight: FontWeight.w500)),
      subtitle: Text(
        subtitle,
        style: TextStyle(color: Colors.grey.shade600, fontSize: 12),
      ),
      trailing: Icon(
        Icons.arrow_forward_ios,
        size: 14,
        color: Colors.grey.shade400,
      ),
      onTap: onTap,
    );
  }

  // Settings Card
  Widget _buildSettingsCard(dynamic appState, dynamic profile) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.shade200),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8.0, vertical: 4.0),
        child: Column(
          children: [
            _buildSettingTile(
              icon: Icons.language,
              title: 'App Language',
              trailing: DropdownButton<String>(
                value: appState.currentLanguage,
                items: const [
                  DropdownMenuItem(value: 'en', child: Text('English')),
                  DropdownMenuItem(value: 'hi', child: Text('हिंदी (Hindi)')),
                  DropdownMenuItem(value: 'mr', child: Text('मराठी (Marathi)')),
                  DropdownMenuItem(
                    value: 'gu',
                    child: Text('ગુજરાતી (Gujarati)'),
                  ),
                  DropdownMenuItem(
                    value: 'pa',
                    child: Text('ਪੰਜਾਬੀ (Punjabi)'),
                  ),
                  DropdownMenuItem(value: 'kn', child: Text('ಕನ್ನಡ (Kannada)')),
                  DropdownMenuItem(value: 'te', child: Text('తెలుగు (Telugu)')),
                ],
                onChanged: (lang) {
                  if (lang != null) appState.setLanguage(lang);
                },
                underline: const SizedBox(),
                style: const TextStyle(fontWeight: FontWeight.w600),
              ),
            ),
            const Divider(height: 1),
            _buildSettingTile(
              icon: Icons.straighten,
              title: 'Preferred Units',
              trailing: Text(
                profile?.areaUnit.toUpperCase() ?? 'ACRES',
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  color: Colors.black87,
                ),
              ),
            ),
            const Divider(height: 1),
            _buildSettingTile(
              icon: Icons.volume_up,
              title: 'Sarvam Voice Replies',
              trailing: Text(
                'ON',
                style: TextStyle(
                  color: Colors.blue.shade700,
                  fontWeight: FontWeight.bold,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildSettingTile({
    required IconData icon,
    required String title,
    required Widget trailing,
  }) {
    return ListTile(
      leading: Icon(icon, color: Colors.blue.shade700, size: 22),
      title: Text(title, style: const TextStyle(fontWeight: FontWeight.w500)),
      trailing: trailing,
      contentPadding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
    );
  }

  // Support Card
  Widget _buildSupportCard(BuildContext context) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.shade200),
      ),
      child: ListView(
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        children: [
          ListTile(
            leading: Icon(Icons.help_outline, color: Colors.blue.shade700),
            title: const Text(
              'Help & Support',
              style: TextStyle(fontWeight: FontWeight.w500),
            ),
            trailing: Icon(
              Icons.arrow_forward_ios,
              size: 14,
              color: Colors.grey.shade400,
            ),
            onTap: () => _showHelpDialog(context),
          ),
          const Divider(height: 1),
          ListTile(
            leading: Icon(Icons.info_outline, color: Colors.blue.shade700),
            title: const Text(
              'AGRI-VYAAN v1.0.0',
              style: TextStyle(fontWeight: FontWeight.w500),
            ),
            trailing: Icon(
              Icons.arrow_forward_ios,
              size: 14,
              color: Colors.grey.shade400,
            ),
            onTap: () {},
          ),
        ],
      ),
    );
  }

  // Logout Button
  Widget _buildLogoutButton(dynamic appState) {
    return SizedBox(
      width: double.infinity,
      height: 50,
      child: OutlinedButton.icon(
        icon: const Icon(Icons.logout, size: 20),
        label: const Text(
          'Logout Session',
          style: TextStyle(fontWeight: FontWeight.w600),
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

  // Feedback Dialog
  void _showFeedbackDialog(BuildContext context) {
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Send Feedback'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Text('We value your feedback!'),
            const SizedBox(height: 16),
            TextField(
              maxLines: 4,
              decoration: InputDecoration(
                hintText: 'Share your thoughts...',
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(8),
                ),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(context),
            style: ElevatedButton.styleFrom(
              backgroundColor: Colors.blue.shade700,
            ),
            child: const Text('Submit'),
          ),
        ],
      ),
    );
  }

  // Share Dialog
  void _showShareDialog(BuildContext context) {
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Share AGRI-VYAAN'),
        content: const Text(
          'Share AGRI-VYAAN with your fellow farmers and help them grow better crops!',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(context),
            style: ElevatedButton.styleFrom(
              backgroundColor: Colors.blue.shade700,
            ),
            child: const Text('Share Now'),
          ),
        ],
      ),
    );
  }

  // Help Dialog
  void _showHelpDialog(BuildContext context) {
    showDialog(
      context: context,
      builder: (context) {
        return AlertDialog(
          title: const Text('AGRI-VYAAN Support'),
          content: const Text(
            'For assistance, contact support at support@agrivyaan.com or call 1800-123-4567.\n\nOur agronomy experts are available 24/7.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Close'),
            ),
          ],
        );
      },
    );
  }
}
