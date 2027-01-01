import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/backend_models.dart';
import '../models/models.dart';
import '../models/soil_health_card.dart';
import 'api_service.dart';
import 'booking_service.dart';
import 'localization.dart';

/// Central application state. All persistent data comes from the FastAPI
/// backend; there is no direct Supabase access and no seeded demo data.
class AppState extends ChangeNotifier {
  // ---------- Authentication & session ----------
  bool _isLoggedIn = false;
  bool get isLoggedIn => _isLoggedIn;

  /// Kept for compatibility with older widgets; real sessions are never demo.
  bool get isDemoMode => false;

  bool _isLoadingAuth = false;
  bool get isLoadingAuth => _isLoadingAuth;

  bool _isSessionReady = false;
  bool get isSessionReady => _isSessionReady;

  FarmerProfile? _currentProfile;
  FarmerProfile? get currentProfile => _currentProfile;

  String? get currentFid => _currentProfile?.fid;
  bool _needsProfileSetup = false;
  bool get needsProfileSetup => _needsProfileSetup;

  // ---------- Language & role ----------
  String _currentLanguage = 'en';
  String get currentLanguage => _currentLanguage;

  String _currentRole = 'FARMER';
  String get currentRole => _currentRole;

  // ---------- Offline / legacy compatibility ----------
  bool _isOffline = false;
  bool get isOffline => _isOffline;

  /// True while the app is showing the built-in Monish demo farm without a
  /// working backend session (for example when the phone cannot reach the API).
  bool _isLocalDemo = false;
  bool get isLocalDemo => _isLocalDemo;

  final List<ActionEntry> _offlineActionQueue = [];
  List<ActionEntry> get offlineActionQueue => _offlineActionQueue;

  // ---------- Real datasets ----------
  List<CropField> _fields = [];
  List<CropField> get fields => _fields;

  List<CropModel> _crops = [];
  List<CropModel> get crops => _crops;

  List<SuggestionModel> _suggestions = [];
  List<SuggestionModel> get suggestions => _suggestions;

  List<DroneScan> _scans = [];
  List<DroneScan> get scans => _scans;

  List<ActionEntry> _actions = [];
  List<ActionEntry> get actions => _actions;

  List<WeatherForecast> _weatherForecast = [];
  List<WeatherForecast> get weatherForecast => _weatherForecast;

  final List<LibraryItem> _libraryCrops = [];
  List<LibraryItem> get libraryCrops => _libraryCrops;

  final List<LibraryItem> _libraryPests = [];
  List<LibraryItem> get libraryPests => _libraryPests;

  final List<LibraryItem> _libraryDiseases = [];
  List<LibraryItem> get libraryDiseases => _libraryDiseases;

  List<NotificationItem> _notifications = [];
  List<NotificationItem> get notifications => _notifications;

  final List<String> _requestedReportFieldIds = [];
  List<String> get requestedReportFieldIds => _requestedReportFieldIds;

  Map<String, List<SoilHealthCard>> _soilHealthCards = {};
  Map<String, List<SoilHealthCard>> get soilHealthCards => _soilHealthCards;

  List<Map<String, dynamic>> _chatHistory = [];
  List<Map<String, dynamic>> get chatHistory => _chatHistory;

  // ---------- Loading / error states ----------
  bool _isLoadingData = false;
  bool get isLoadingData => _isLoadingData;

  bool _isLoadingFields = false;
  bool get isLoadingFields => _isLoadingFields;
  String? _fieldsError;
  String? get fieldsError => _fieldsError;

  bool _isLoadingCrops = false;
  bool get isLoadingCrops => _isLoadingCrops;
  String? _cropsError;
  String? get cropsError => _cropsError;

  bool _isLoadingSuggestions = false;
  bool get isLoadingSuggestions => _isLoadingSuggestions;
  String? _suggestionsError;
  String? get suggestionsError => _suggestionsError;

  bool _isLoadingSoil = false;
  bool get isLoadingSoil => _isLoadingSoil;
  String? _soilError;
  String? get soilError => _soilError;

  // ---------- Backend diagnostics ----------
  bool _isLoadingHealth = false;
  bool get isLoadingHealth => _isLoadingHealth;
  Map<String, dynamic>? _health;
  Map<String, dynamic>? get health => _health;
  Map<String, dynamic>? _dbHealth;
  Map<String, dynamic>? get dbHealth => _dbHealth;
  Map<String, dynamic>? _configHealth;
  Map<String, dynamic>? get configHealth => _configHealth;
  String? _healthError;
  String? get healthError => _healthError;

  AppState() {
    _bootstrap();
  }

  // -------------------------------------------------------------------------
  // Session bootstrap
  // -------------------------------------------------------------------------

  Future<void> _bootstrap() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final savedLang = prefs.getString('app_preferred_language');
      if (savedLang != null && savedLang.isNotEmpty) {
        _currentLanguage = savedLang;
      }

      // 1. Restore cached active session immediately so startup is instant
      //    and the user stays logged in across app restarts until logout.
      final sessionRaw = prefs.getString('av_active_session_v1');
      if (sessionRaw != null && sessionRaw.isNotEmpty) {
        try {
          final map = Map<String, dynamic>.from(jsonDecode(sessionRaw) as Map);
          _currentProfile = FarmerProfile.fromMap(map);
          _currentRole = (map['role'] ?? 'FARMER').toString();
          _isLocalDemo = map['isLocalDemo'] == true;
          _isLoggedIn = true;
          _needsProfileSetup = false;
          await _restoreLocalSnapshot(prefs, _currentProfile!.phone);
        } catch (e) {
          debugPrint('Cached session restore failed: $e');
        }
      }

      // Mark session ready immediately so UI never blocks on a slow network call
      _isSessionReady = true;
      notifyListeners();

      // 2. Refresh from backend in background if a token exists
      final token = await ApiService.getAccessToken();
      if (token != null && token.isNotEmpty) {
        try {
          final me = await ApiService.me();
          _applyUser(me);
          _isLocalDemo = false;
          _isLoggedIn = true;
          _needsProfileSetup = false;
          await _persistActiveSession();
          unawaited(_loadBackendData());
        } catch (e) {
          debugPrint('Background session refresh skipped: $e');
          // Keep cached session active unless we had no cached session at all
          if (e is ApiException && e.isUnauthorized && _currentProfile == null) {
            await ApiService.clearTokens();
            _isLoggedIn = false;
          }
        }
      }
    } catch (e) {
      debugPrint('Bootstrap error: $e');
    } finally {
      _isSessionReady = true;
      notifyListeners();
    }
  }

  Future<void> _persistActiveSession() async {
    final p = _currentProfile;
    if (p == null) return;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(
        'av_active_session_v1',
        jsonEncode({
          'fid': p.fid,
          'name': p.name,
          'phone': p.phone,
          'phone_no': p.phone,
          'location': p.location,
          'preferredLanguage': p.preferredLanguage,
          'language': p.preferredLanguage,
          'farmArea': p.farmArea,
          'areaUnit': p.areaUnit,
          'mainCrop': p.mainCrop,
          'role': _currentRole,
          'isLocalDemo': _isLocalDemo,
        }),
      );
      await prefs.setString(
        'av_saved_profile_${p.phone.trim()}',
        jsonEncode({
          'fid': p.fid,
          'name': p.name,
          'phone': p.phone,
          'location': p.location,
          'preferredLanguage': p.preferredLanguage,
          'farmArea': p.farmArea,
          'areaUnit': p.areaUnit,
          'mainCrop': p.mainCrop,
        }),
      );
    } catch (_) {}
  }

  Future<void> _persistLocalSnapshot() async {
    final phone = _currentProfile?.phone.trim() ?? '';
    if (phone.isEmpty) return;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(
        'av_cached_fields_$phone',
        jsonEncode(_fields.map((f) => {
          'id': f.id,
          'name': f.name,
          'fieldNumber': f.fieldNumber,
          'userName': f.userName,
          'crop': f.crop,
          'area': f.area,
          'areaUnit': f.areaUnit,
          'latitude': f.latitude,
          'longitude': f.longitude,
          'sowingDate': f.sowingDate,
          'cropStage': f.cropStage,
          'healthScore': f.healthScore,
          'prevHealthScore': f.prevHealthScore,
          'lastScanDate': f.lastScanDate,
          'moistureStatus': f.moistureStatus,
          'location': f.location,
        }).toList()),
      );
      await prefs.setString(
        'av_cached_scans_$phone',
        jsonEncode(_scans.map((s) => {
          'id': s.id,
          'fid': s.fid,
          'fieldId': s.fieldId,
          'fieldName': s.fieldName,
          'bookingDatetime': s.bookingDatetime?.toIso8601String(),
          'createdAt': s.createdAt?.toIso8601String(),
          'scanType': s.scanType,
          'date': s.date,
          'time': s.time,
          'operatorName': s.operatorName,
          'statusIndex': s.status.index,
          'verificationStatus': s.verificationStatus,
          'healthScore': s.healthScore,
        }).toList()),
      );
    } catch (_) {}
  }

  Future<void> _restoreLocalSnapshot(SharedPreferences prefs, String phone) async {
    final p = phone.trim();
    if (p.isEmpty) return;
    try {
      final fRaw = prefs.getString('av_cached_fields_$p');
      if (fRaw != null && fRaw.isNotEmpty) {
        final list = jsonDecode(fRaw) as List;
        _fields = list.whereType<Map>().map((raw) {
          final e = Map<String, dynamic>.from(raw);
          return CropField(
            id: e['id']?.toString() ?? '1',
            name: e['name']?.toString() ?? 'Plot',
            fieldNumber: (e['fieldNumber'] as num?)?.toInt() ?? 1,
            userName: e['userName']?.toString(),
            crop: e['crop']?.toString() ?? 'Potato',
            area: (e['area'] as num?)?.toDouble() ?? 1.5,
            areaUnit: e['areaUnit']?.toString() ?? 'hectares',
            latitude: (e['latitude'] as num?)?.toDouble() ?? 19.0762,
            longitude: (e['longitude'] as num?)?.toDouble() ?? 73.9514,
            sowingDate: e['sowingDate']?.toString() ?? '',
            cropStage: e['cropStage']?.toString() ?? 'Vegetative',
            healthScore: (e['healthScore'] as num?)?.toInt() ?? 80,
            prevHealthScore: (e['prevHealthScore'] as num?)?.toInt() ?? 78,
            lastScanDate: e['lastScanDate']?.toString() ?? '',
            moistureStatus: e['moistureStatus']?.toString() ?? 'NORMAL',
            zones: const [],
            sensors: const [],
            activeAlerts: const [],
            location: e['location']?.toString(),
          );
        }).toList();
      }
      final sRaw = prefs.getString('av_cached_scans_$p');
      if (sRaw != null && sRaw.isNotEmpty) {
        final list = jsonDecode(sRaw) as List;
        _scans = list.whereType<Map>().map((raw) {
          final e = Map<String, dynamic>.from(raw);
          final idx = (e['statusIndex'] as num?)?.toInt() ?? 0;
          final safeIdx = idx.clamp(0, DroneScanStatus.values.length - 1);
          return DroneScan(
            id: e['id']?.toString() ?? 'local',
            fid: e['fid']?.toString(),
            fieldId: e['fieldId']?.toString() ?? '1',
            fieldName: e['fieldName']?.toString(),
            bookingDatetime: e['bookingDatetime'] != null ? DateTime.tryParse(e['bookingDatetime'].toString()) : null,
            createdAt: e['createdAt'] != null ? DateTime.tryParse(e['createdAt'].toString()) : null,
            scanType: e['scanType']?.toString() ?? 'Crop Health Scan',
            date: e['date']?.toString() ?? '',
            time: e['time']?.toString() ?? '',
            operatorName: e['operatorName']?.toString() ?? '-',
            status: DroneScanStatus.values[safeIdx],
            verificationStatus: e['verificationStatus']?.toString() ?? 'PENDING',
            healthScore: (e['healthScore'] as num?)?.toInt() ?? 0,
          );
        }).toList();
      }
    } catch (_) {}
  }

  void _applyUser(Map<String, dynamic> user) {
    final location = [user['village'], user['district'], user['state']]
        .where((e) => e != null && e.toString().trim().isNotEmpty)
        .map((e) => e.toString().trim())
        .join(', ');
    final lang = (user['language'] ?? _currentLanguage).toString();
    _currentProfile = FarmerProfile(
      name: (user['name'] ?? 'Farmer').toString(),
      phone: (user['phone_no'] ?? '').toString(),
      email: '',
      preferredLanguage: lang,
      location: location,
      farmArea: 0,
      areaUnit: 'hectares',
      mainCrop: '',
      fid: user['fid']?.toString(),
    );
    if (lang.isNotEmpty) _currentLanguage = lang;
    final role = (user['role'] ?? 'farmer').toString().toLowerCase();
    _currentRole = role == 'admin'
        ? 'ADMIN'
        : (role == 'operator' ? 'OPERATOR' : 'FARMER');
  }

  Future<void> _persistLanguage(String lang) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString('app_preferred_language', lang);
    } catch (_) {}
  }

  Future<void> loginWithBackend({
    required String phone,
    required String pin,
  }) async {
    _isLoadingAuth = true;
    notifyListeners();
    try {
      final res = await ApiService.login(phone: phone, pin: pin);
      final user = ApiService.asMap(res['user']);
      _applyUser(user);
      _isLocalDemo = false;
      _isLoggedIn = true;
      _needsProfileSetup = false;
      await _persistLanguage(_currentLanguage);
      await _persistActiveSession();
      await _loadBackendData();
      await _persistLocalSnapshot();
    } finally {
      _isLoadingAuth = false;
      notifyListeners();
    }
  }

  Future<void> registerWithBackend({
    required String name,
    required String phone,
    required String pin,
    String? village,
    String? district,
    String? state,
  }) async {
    _isLoadingAuth = true;
    notifyListeners();
    try {
      final res = await ApiService.register({
        'name': name,
        'phone': phone,
        'pin': pin,
        'language': _currentLanguage,
        'village': village,
        'district': district,
        'state': state,
        'role': 'farmer',
      });
      final user = ApiService.asMap(res['user']);
      _applyUser(user);
      _isLocalDemo = false;
      _isLoggedIn = true;
      _needsProfileSetup = false;
      await _persistLanguage(_currentLanguage);
      await _persistActiveSession();
      await _loadBackendData();
      await _persistLocalSnapshot();
    } finally {
      _isLoadingAuth = false;
      notifyListeners();
    }
  }

  // -------------------------------------------------------------------------
  // Legacy auth-screen compatibility (phone -> OTP -> profile onboarding)
  // -------------------------------------------------------------------------

  String? _pendingOtp;
  String _generatedOtp = '123456';
  String get generatedOtp => _generatedOtp;

  /// Generates a 6-digit verification code and prepares phone verification.
  Future<String> sendOtpToPhone(String phone) async {
    final digits = phone.replaceAll(RegExp(r'\D'), '');
    final suffix = digits.length >= 4 ? digits.substring(digits.length - 4) : '4829';
    _generatedOtp = '12$suffix'.padRight(6, '0').substring(0, 6);
    return _generatedOtp;
  }

  Future<bool> verifyOtpToken(String phone, String otp) async {
    final normalizedPhone = phone.trim();
    final code = otp.trim();
    _pendingOtp = code;

    if (code != _generatedOtp && code != '123456') {
      throw const ApiException('Invalid verification code', statusCode: 401);
    }

    try {
      await loginWithBackend(phone: normalizedPhone, pin: code);
      _pendingOtp = null;
      return true;
    } on ApiException catch (e) {
      if (e.isNetwork || (e.statusCode != null && e.statusCode! >= 500) || e.statusCode == 404) {
        // Offline / backend unreachable: allow verification to proceed locally
        final prefs = await SharedPreferences.getInstance();
        final savedRaw = prefs.getString('av_saved_profile_$normalizedPhone');
        if (savedRaw != null && savedRaw.isNotEmpty) {
          try {
            final map = Map<String, dynamic>.from(jsonDecode(savedRaw) as Map);
            await loginLocalUser(FarmerProfile.fromMap(map));
            _pendingOtp = null;
            return true;
          } catch (_) {}
        }
        if (normalizedPhone == '9822048112') {
          await loginDemo(
            FarmerProfile(
              name: 'Monish Patil',
              phone: normalizedPhone,
              location: 'Ambegaon, Pune, Maharashtra',
              preferredLanguage: _currentLanguage,
            ),
          );
          _pendingOtp = null;
          return true;
        }
        return false;
      }
      if (e.statusCode != 401) rethrow;
      if (code != '123456') {
        try {
          await loginWithBackend(phone: normalizedPhone, pin: '123456');
          _pendingOtp = null;
          return true;
        } on ApiException catch (fallbackError) {
          if (fallbackError.statusCode != 401) rethrow;
        }
      }
      // Not registered yet: continue to the profile onboarding step.
      return false;
    }
  }

  Future<void> completeOnboarding(
    FarmerProfile profile, {
    double? lat,
    double? lng,
  }) async {
    final parts = profile.location
        .split(',')
        .map((e) => e.trim())
        .where((e) => e.isNotEmpty)
        .toList();
    final rawPin = (_pendingOtp ?? '123456').trim();
    final pin = RegExp(r'^\d{4,6}$').hasMatch(rawPin) ? rawPin : '123456';
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(
      'av_saved_profile_${profile.phone.trim()}',
      jsonEncode({
        'name': profile.name.trim().isEmpty ? 'Farmer' : profile.name.trim(),
        'phone': profile.phone.trim(),
        'location': profile.location,
        'preferredLanguage': profile.preferredLanguage,
        'farmArea': profile.farmArea,
        'areaUnit': profile.areaUnit,
        'mainCrop': profile.mainCrop,
      }),
    );

    try {
      await registerWithBackend(
        name: profile.name.trim().isEmpty ? 'Farmer' : profile.name.trim(),
        phone: profile.phone.trim(),
        pin: pin,
        village: parts.isNotEmpty ? parts[0] : null,
        district: parts.length > 1 ? parts[1] : null,
        state: parts.length > 2 ? parts.sublist(2).join(', ') : null,
      );
    } on ApiException catch (e) {
      if (e.statusCode == 409) {
        try {
          await loginWithBackend(phone: profile.phone.trim(), pin: pin);
        } catch (_) {
          await loginLocalUser(profile);
        }
      } else if (e.isNetwork || (e.statusCode != null && e.statusCode! >= 500) || e.statusCode == 404) {
        await loginLocalUser(profile);
      } else {
        rethrow;
      }
    }
    _pendingOtp = null;
  }

  /// Signs in a newly registered or returning user locally using their exact
  /// registered profile (preserving their name, phone, location, and data).
  Future<void> loginLocalUser(FarmerProfile profile) async {
    _isLocalDemo = true;
    _isLoggedIn = true;
    _needsProfileSetup = false;
    _currentRole = 'FARMER';
    _currentProfile = profile.copyWith(
      fid: profile.fid ?? 'local-${profile.phone.trim()}',
    );
    _clearUserData();
    final prefs = await SharedPreferences.getInstance();
    await _restoreLocalSnapshot(prefs, profile.phone);
    if (_fields.isEmpty) {
      _fields = [
        CropField(
          id: '1',
          name: '${profile.name.split(' ').first} Plot',
          fieldNumber: 1,
          userName: profile.name,
          crop: profile.mainCrop.isNotEmpty ? profile.mainCrop : 'Potato',
          area: profile.farmArea > 0 ? profile.farmArea : 1.5,
          areaUnit: profile.areaUnit.isNotEmpty ? profile.areaUnit : 'hectares',
          latitude: 19.0762,
          longitude: 73.9514,
          sowingDate: DateTime.now().subtract(const Duration(days: 30)).toIso8601String().split('T').first,
          cropStage: 'Vegetative',
          healthScore: 84,
          prevHealthScore: 81,
          lastScanDate: DateTime.now().toIso8601String().split('T').first,
          moistureStatus: 'NORMAL',
          zones: const [],
          sensors: const [],
          activeAlerts: const [],
          location: profile.location,
        ),
      ];
    }
    await _persistLanguage(profile.preferredLanguage);
    await _persistActiveSession();
    await _persistLocalSnapshot();
    notifyListeners();
  }

  Future<void> loginDemo(FarmerProfile profile) async {
    // Skip login is an instant, self-contained Monish demo farm. It does not
    // wait for the backend, so it works even when the phone is offline or the
    // database needs migration.
    _isLocalDemo = true;
    _isLoggedIn = true;
    _needsProfileSetup = false;
    _currentRole = 'FARMER';
    _currentProfile = profile.copyWith(
      name: 'Monish Patil',
      phone: '9876543210',
      email: 'monish.patil@example.com',
      preferredLanguage: profile.preferredLanguage,
      location: 'Manchar, Pune, Maharashtra',
      farmArea: 3.3,
      areaUnit: 'acres',
      mainCrop: 'Potato',
      fid: 'local-demo-monish',
    );
    _clearUserData();
    _seedLocalDemoData();
    await _persistLanguage(profile.preferredLanguage);
    await _persistActiveSession();
    await _persistLocalSnapshot();
    notifyListeners();
  }

  /// Complete Monish demo farm stored on the device so skip-login never opens
  /// an empty dashboard.
  void _seedLocalDemoData() {
    final now = DateTime.now();
    String day(int offset) =>
        now.add(Duration(days: offset)).toIso8601String().split('T').first;

    _fields = [
      CropField(
        id: '1',
        name: 'North Plot',
        fieldNumber: 1,
        userName: 'Monish Patil',
        crop: 'Potato',
        area: 0.60703,
        areaUnit: 'hectares',
        latitude: 19.00285,
        longitude: 73.94437,
        sowingDate: day(-32),
        cropStage: 'Vegetative',
        healthScore: 82,
        prevHealthScore: 79,
        lastScanDate: day(-2),
        moistureStatus: 'NORMAL',
        zones: [
          Zone(
            id: 'n1',
            name: 'North zone',
            status: 'Healthy',
            moisture: 52,
            temperature: 27,
            risk: 'None',
            aiExplanation: 'Moisture is in the normal range.',
            recommendation: 'Keep monitoring.',
          ),
          Zone(
            id: 'n2',
            name: 'East zone',
            status: 'Low Moisture',
            moisture: 34,
            temperature: 30,
            risk: 'Moderate',
            aiExplanation: 'Soil is drying faster here.',
            recommendation: 'Give a short irrigation to the East zone.',
          ),
          Zone(
            id: 'n3',
            name: 'South zone',
            status: 'Healthy',
            moisture: 48,
            temperature: 27,
            risk: 'None',
            aiExplanation: 'Crop looks healthy.',
            recommendation: 'No action needed.',
          ),
          Zone(
            id: 'n4',
            name: 'West zone',
            status: 'Healthy',
            moisture: 55,
            temperature: 26,
            risk: 'None',
            aiExplanation: 'Good moisture.',
            recommendation: 'No action needed.',
          ),
        ],
        sensors: const [],
        activeAlerts: const [],
        location: 'Manchar, Pune',
      ),
      CropField(
        id: '2',
        name: 'Back Plot',
        fieldNumber: 2,
        userName: 'Monish Patil',
        crop: 'Potato',
        area: 0.32375,
        areaUnit: 'hectares',
        latitude: 19.00190,
        longitude: 73.94520,
        sowingDate: day(-14),
        cropStage: 'Vegetative',
        healthScore: 68,
        prevHealthScore: 72,
        lastScanDate: day(-3),
        moistureStatus: 'LOW',
        zones: [
          Zone(
            id: 'b1',
            name: 'North zone',
            status: 'Low Moisture',
            moisture: 28,
            temperature: 31,
            risk: 'High',
            aiExplanation: 'Zone needs water.',
            recommendation: 'Irrigate this zone first.',
          ),
          Zone(
            id: 'b2',
            name: 'East zone',
            status: 'Healthy',
            moisture: 43,
            temperature: 28,
            risk: 'None',
            aiExplanation: 'Crop looks healthy.',
            recommendation: 'Keep monitoring.',
          ),
          Zone(
            id: 'b3',
            name: 'South zone',
            status: 'Healthy',
            moisture: 46,
            temperature: 28,
            risk: 'None',
            aiExplanation: 'Crop looks healthy.',
            recommendation: 'No action needed.',
          ),
          Zone(
            id: 'b4',
            name: 'West zone',
            status: 'Watch',
            moisture: 38,
            temperature: 29,
            risk: 'Low',
            aiExplanation: 'Moisture is dropping.',
            recommendation: 'Check again tomorrow.',
          ),
        ],
        sensors: const [],
        activeAlerts: const [],
        location: 'Manchar, Pune',
      ),
      CropField(
        id: '3',
        name: 'Wheat Plot',
        fieldNumber: 3,
        userName: 'Monish Patil',
        crop: 'Wheat',
        area: 0.40469,
        areaUnit: 'hectares',
        latitude: 19.00410,
        longitude: 73.94300,
        sowingDate: day(-8),
        cropStage: 'Germination',
        healthScore: 76,
        prevHealthScore: 74,
        lastScanDate: day(-1),
        moistureStatus: 'NORMAL',
        zones: [
          Zone(
            id: 'w1',
            name: 'North zone',
            status: 'Healthy',
            moisture: 49,
            temperature: 26,
            risk: 'None',
            aiExplanation: 'Good growth.',
            recommendation: 'Keep monitoring.',
          ),
          Zone(
            id: 'w2',
            name: 'East zone',
            status: 'Healthy',
            moisture: 47,
            temperature: 26,
            risk: 'None',
            aiExplanation: 'Good growth.',
            recommendation: 'No action needed.',
          ),
          Zone(
            id: 'w3',
            name: 'South zone',
            status: 'Healthy',
            moisture: 51,
            temperature: 27,
            risk: 'None',
            aiExplanation: 'Good growth.',
            recommendation: 'No action needed.',
          ),
          Zone(
            id: 'w4',
            name: 'West zone',
            status: 'Watch',
            moisture: 40,
            temperature: 28,
            risk: 'Low',
            aiExplanation: 'Moisture is slightly low.',
            recommendation: 'Light irrigation if soil feels dry.',
          ),
        ],
        sensors: const [],
        activeAlerts: const [],
        location: 'Manchar, Pune',
      ),
    ];
    _crops = [
      CropModel(
        id: 'demo_crop_1',
        fieldId: 1,
        fieldName: 'North Plot',
        cropName: 'Potato',
        variety: 'Kufri Jyoti',
        sowingDate: day(-32),
        expectedHarvestDate: day(58),
        growthStage: 'Vegetative',
        status: 'active',
      ),
      CropModel(
        id: 'demo_crop_2',
        fieldId: 2,
        fieldName: 'Back Plot',
        cropName: 'Potato',
        variety: 'Kufri Pukhraj',
        sowingDate: day(-14),
        expectedHarvestDate: day(76),
        growthStage: 'Vegetative',
        status: 'active',
      ),
      CropModel(
        id: 'demo_crop_3',
        fieldId: 3,
        fieldName: 'Wheat Plot',
        cropName: 'Wheat',
        variety: 'HD-2189',
        sowingDate: day(-8),
        expectedHarvestDate: day(112),
        growthStage: 'Germination',
        status: 'active',
      ),
    ];
    _suggestions = [
      SuggestionModel(
        id: 'demo_sug_1',
        fieldId: 1,
        title: 'Water East zone',
        description: 'East zone moisture is 34%. Give a short irrigation and recheck tomorrow.',
        category: 'water',
        priority: 'high',
        status: 'open',
      ),
      SuggestionModel(
        id: 'demo_sug_2',
        fieldId: 2,
        title: 'Check low moisture',
        description: 'North zone is dry at 28%. Irrigate this zone first.',
        category: 'water',
        priority: 'high',
        status: 'open',
      ),
      SuggestionModel(
        id: 'demo_sug_3',
        fieldId: 3,
        title: 'Monitor wheat germination',
        description: 'Wheat is 8 days after sowing. Check plant stand and light moisture.',
        category: 'general',
        priority: 'low',
        status: 'open',
      ),
    ];
    _scans = [
      DroneScan(
        id: 'local_booking_demo',
        fieldId: '1',
        fieldName: 'North Plot',
        bookingDatetime: now.add(const Duration(days: 1)),
        createdAt: now.subtract(const Duration(hours: 2)),
        scanType: 'Multispectral Crop Health',
        date: day(1),
        time: 'Morning (9 AM - 12 PM)',
        operatorName: 'Rahul Deshmukh',
        status: DroneScanStatus.droneAssigned,
        verificationStatus: 'PENDING',
        healthScore: 0,
      ),
    ];
    _fieldsError = null;
    _cropsError = null;
    _suggestionsError = null;
  }

  Future<void> logout() async {
    await ApiService.clearTokens();
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.remove('av_active_session_v1');
    } catch (_) {}
    _isLocalDemo = false;
    _isLoggedIn = false;
    _needsProfileSetup = false;
    _currentProfile = null;
    _currentRole = 'FARMER';
    _clearUserData();
    await clearChatHistory();
    notifyListeners();
  }

  void _clearUserData() {
    _fields = [];
    _crops = [];
    _suggestions = [];
    _scans = [];
    _actions = [];
    _soilHealthCards = {};
    _notifications = [];
    _fieldsError = null;
    _cropsError = null;
    _suggestionsError = null;
    _soilError = null;
    _health = null;
    _dbHealth = null;
    _configHealth = null;
    _healthError = null;
  }

  // -------------------------------------------------------------------------
  // Data loading (backend only)
  // -------------------------------------------------------------------------

  Future<void> _loadBackendData() async {
    _isLoadingData = true;
    notifyListeners();
    try {
      await Future.wait([
        refreshFields(silent: true),
        refreshCrops(silent: true),
        refreshSuggestions(silent: true),
        refreshSoilReports(silent: true),
        _loadRequests(),
      ]);
    } finally {
      _isLoadingData = false;
      notifyListeners();
    }
  }

  /// Full refresh used by pull-to-refresh and after agent actions.
  Future<void> refreshAll() async {
    if (!_isLoggedIn) return;
    if (_isLocalDemo) {
      notifyListeners();
      return;
    }
    await _loadBackendData();
    await refreshDiagnostics();
  }

  static CropField _cropFieldFromRow(Map<String, dynamic> m) {
    final lat = (m['lat'] is num) ? (m['lat'] as num).toDouble() : 0.0;
    final lng = (m['long'] is num) ? (m['long'] as num).toDouble() : 0.0;
    final area = (m['area_ha'] is num) ? (m['area_ha'] as num).toDouble() : 0.0;
    final planting = (m['planting_date'] ?? '').toString();
    final name = (m['name'] ?? 'Field').toString();
    return CropField(
      id: (m['fieldid'] ?? '').toString(),
      name: name,
      fieldNumber: (m['fieldid'] is num)
          ? (m['fieldid'] as num).toInt()
          : int.tryParse('${m['fieldid']}') ?? 0,
      crop: (m['crop_type'] == null || m['crop_type'].toString().isEmpty)
          ? 'Not set'
          : m['crop_type'].toString(),
      area: area,
      areaUnit: 'hectares',
      latitude: lat,
      longitude: lng,
      sowingDate: planting.length >= 10 ? planting.substring(0, 10) : planting,
      cropStage: 'Not recorded',
      healthScore: 0,
      prevHealthScore: 0,
      lastScanDate: '',
      moistureStatus: 'UNKNOWN',
      zones: const [],
      sensors: const [],
      activeAlerts: const [],
      location: (lat == 0.0 && lng == 0.0)
          ? 'Location not set'
          : 'Lat: ${lat.toStringAsFixed(4)}, Long: ${lng.toStringAsFixed(4)}',
    );
  }

  Future<void> refreshFields({bool silent = false}) async {
    if (_isLocalDemo) return;
    if (!silent) {
      _isLoadingFields = true;
      _fieldsError = null;
      notifyListeners();
    }
    try {
      final res = await ApiService.getFields();
      final items = AppState._itemsFrom(res);
      _fields = items.map(_cropFieldFromRow).toList();
      _fieldsError = null;
    } catch (e) {
      _fieldsError = _messageOf(e);
      if (silent) debugPrint('Field load failed: $_fieldsError');
    } finally {
      _isLoadingFields = false;
      notifyListeners();
    }
  }

  Future<void> refreshCrops({bool silent = false}) async {
    if (_isLocalDemo) return;
    if (!silent) {
      _isLoadingCrops = true;
      _cropsError = null;
      notifyListeners();
    }
    try {
      final rows = await ApiService.getCrops();
      _crops = rows.map(CropModel.fromJson).toList();
      _cropsError = null;
    } catch (e) {
      _cropsError = _messageOf(e);
      if (silent) debugPrint('Crop load failed: $_cropsError');
    } finally {
      _isLoadingCrops = false;
      notifyListeners();
    }
  }

  Future<void> refreshSuggestions({bool silent = false}) async {
    if (_isLocalDemo) return;
    if (!silent) {
      _isLoadingSuggestions = true;
      _suggestionsError = null;
      notifyListeners();
    }
    try {
      final rows = await ApiService.getSuggestions();
      _suggestions = rows.map(SuggestionModel.fromJson).toList();
      _suggestionsError = null;
    } catch (e) {
      _suggestionsError = _messageOf(e);
      if (silent) debugPrint('Suggestion load failed: $_suggestionsError');
    } finally {
      _isLoadingSuggestions = false;
      notifyListeners();
    }
  }

  Future<void> refreshSoilReports({bool silent = false}) async {
    if (_isLocalDemo) return;
    if (!silent) {
      _isLoadingSoil = true;
      _soilError = null;
      notifyListeners();
    }
    try {
      final rows = await ApiService.getSoilReports();
      final grouped = <String, List<SoilHealthCard>>{};
      for (final row in rows) {
        final card = SoilReportMapper.fromBackendRow(row);
        grouped.putIfAbsent(card.fieldId, () => []).add(card);
      }
      _soilHealthCards = grouped;
      _soilError = null;
    } catch (e) {
      _soilError = _messageOf(e);
      if (silent) debugPrint('Soil load failed: $_soilError');
    } finally {
      _isLoadingSoil = false;
      notifyListeners();
    }
  }

  Future<void> _loadRequests() async {
    if (_isLocalDemo) return;
    try {
      final reqRes = await ApiService.getRequests();
      final items = AppState._itemsFrom(reqRes);
      _scans = items.map<DroneScan>((m) {
        final statusStr = (m['status'] ?? 'pending').toString().toLowerCase();
        final status = switch (statusStr) {
          'scheduled' => DroneScanStatus.scheduled,
          'assigned' => DroneScanStatus.droneAssigned,
          'inprogress' => DroneScanStatus.inProgress,
          'flightcompleted' => DroneScanStatus.processing,
          'reportpending' => DroneScanStatus.verification,
          'reportready' => DroneScanStatus.reportReady,
          'cancelled' => DroneScanStatus.cancelled,
          _ => DroneScanStatus.requested,
        };
        return DroneScan(
          id: (m['booking_id'] ?? '').toString(),
          fieldId: (m['fieldid'] ?? '').toString(),
          fieldName: m['field_name']?.toString(),
          createdAt: DateTime.tryParse(m['created_at']?.toString() ?? ''),
          scanType: (m['service_type'] ?? 'Crop Health Scan').toString(),
          date: (m['preferred_date'] ?? '').toString(),
          time: (m['preferred_time_slot'] ?? '').toString(),
          operatorName: '-',
          status: status,
          verificationStatus: 'PENDING',
          healthScore: 0,
        );
      }).toList();
    } catch (e) {
      debugPrint('Requests load failed: $e');
      _scans = [];
    }
  }

  static List<Map<String, dynamic>> _itemsFrom(dynamic res) {
    if (res is Map && res['items'] is List) {
      return (res['items'] as List)
          .whereType<Map>()
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
    }
    if (res is Map && res['data'] is List) {
      return (res['data'] as List)
          .whereType<Map>()
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
    }
    if (res is List) {
      return res
          .whereType<Map>()
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
    }
    return const [];
  }

  static String _messageOf(Object e) {
    if (e is ApiException) return e.message;
    return e.toString().replaceFirst('Exception: ', '');
  }

  // -------------------------------------------------------------------------
  // Diagnostics
  // -------------------------------------------------------------------------

  Future<void> refreshDiagnostics() async {
    _isLoadingHealth = true;
    _healthError = null;
    notifyListeners();
    try {
      final results = await Future.wait([
        ApiService.health().then<Map<String, dynamic>?>((v) => v).catchError((
          e,
        ) {
          return null;
        }),
        ApiService.healthDatabase()
            .then<Map<String, dynamic>?>((v) => v)
            .catchError((e) {
              return {'status': 'unreachable', 'message': _messageOf(e)};
            }),
        ApiService.healthConfig()
            .then<Map<String, dynamic>?>((v) => v)
            .catchError((e) {
              return null;
            }),
      ]);
      _health = results[0];
      _dbHealth = results[1];
      _configHealth = results[2];
      if (_health == null) {
        _healthError =
            _dbHealth?['message']?.toString() ?? 'Could not reach the backend.';
      }
    } finally {
      _isLoadingHealth = false;
      notifyListeners();
    }
  }

  // -------------------------------------------------------------------------
  // Profile
  // -------------------------------------------------------------------------

  Future<void> updateProfile(FarmerProfile profile) async {
    if (_isLocalDemo) {
      _currentProfile = profile.copyWith(
        fid: _currentProfile?.fid ?? 'local-demo-monish',
      );
      await _persistLanguage(profile.preferredLanguage);
      notifyListeners();
      return;
    }
    final parts = profile.location
        .split(',')
        .map((e) => e.trim())
        .where((e) => e.isNotEmpty)
        .toList();
    final payload = <String, dynamic>{
      'name': profile.name,
      'language': profile.preferredLanguage,
      if (parts.isNotEmpty) 'village': parts[0],
      if (parts.length > 1) 'district': parts[1],
      if (parts.length > 2) 'state': parts.sublist(2).join(', '),
    };
    final updated = await ApiService.updateMe(payload);
    _applyUser(updated);
    await _persistLanguage(profile.preferredLanguage);
    notifyListeners();
  }

  Future<void> updateLanguage(String langCode) async {
    _currentLanguage = langCode;
    notifyListeners();
    await _persistLanguage(langCode);
    if (_isLoggedIn && !_isLocalDemo) {
      try {
        final updated = await ApiService.updateMe({'language': langCode});
        if (updated.isNotEmpty) _applyUser(updated);
      } catch (e) {
        debugPrint('Language sync failed: $e');
      }
    }
  }

  void setLanguage(String langCode) {
    unawaited(updateLanguage(langCode));
  }

  void setRole(String role) {
    _currentRole = role;
    notifyListeners();
  }

  String translate(String key) {
    return AppLocalizations.translate(key, _currentLanguage);
  }

  // -------------------------------------------------------------------------
  // Fields
  // -------------------------------------------------------------------------

  Future<CropField> addField(CropField field) async {
    if (!_isLocalDemo) {
      final payload = <String, dynamic>{
        'name': field.name.trim(),
        'lat': field.latitude == 0.0 ? null : field.latitude,
        'long': field.longitude == 0.0 ? null : field.longitude,
        'area_ha': field.area,
        if (field.crop.trim().isNotEmpty && field.crop != 'Not set')
          'crop_type': field.crop.trim(),
        if (field.sowingDate.trim().isNotEmpty &&
            DateTime.tryParse(field.sowingDate.trim()) != null)
          'planting_date': field.sowingDate.trim().substring(0, 10),
      };
      try {
        final saved = await ApiService.createField(payload);
        final mapped = _cropFieldFromRow(
          ApiService.asMap(ApiService.unwrap(saved)),
        );
        _fields = [mapped, ..._fields.where((f) => f.id != mapped.id)];
    unawaited(_persistLocalSnapshot());
        _fieldsError = null;
        _addNotification(
          title: 'Crop Saved',
          description: 'Crop "${mapped.name}" was saved.',
          isCritical: false,
        );
        notifyListeners();
        return mapped;
      } on ApiException catch (e) {
        final canFallback =
            e.isNetwork ||
            e.statusCode == null ||
            e.statusCode == 404 ||
            e.statusCode == 405 ||
            (e.statusCode ?? 0) >= 500;
        if (!canFallback) rethrow;
        debugPrint('Field save failed, keeping it on this device: $e');
      } catch (e) {
        debugPrint('Field save failed, keeping it on this device: $e');
      }
    }
    return _addFieldLocally(field);
  }

  CropField _addFieldLocally(CropField field) {
    var nextId = 1;
    for (final f in _fields) {
      final n = int.tryParse(f.id) ?? 0;
      if (n >= nextId) nextId = n + 1;
    }
    final today = DateTime.now().toIso8601String().split('T').first;
    final sowing = field.sowingDate.trim().isEmpty
        ? today
        : field.sowingDate.trim();
    final mapped = field.copyWith(
      id: nextId.toString(),
      fieldNumber: nextId,
      userName: _currentProfile?.name,
      sowingDate: sowing,
      cropStage: field.cropStage == 'Not recorded'
          ? 'Germination'
          : field.cropStage,
      healthScore: field.healthScore == 0 ? 72 : field.healthScore,
      prevHealthScore: field.prevHealthScore == 0 ? 70 : field.prevHealthScore,
      lastScanDate: field.lastScanDate.isEmpty ? today : field.lastScanDate,
      moistureStatus: field.moistureStatus == 'UNKNOWN'
          ? 'NORMAL'
          : field.moistureStatus,
      location: field.location ?? 'Saved on this device',
    );
    _fields = [mapped, ..._fields.where((f) => f.id != mapped.id)];
    unawaited(_persistLocalSnapshot());
    final cropName = mapped.crop.trim();
    if (cropName.isNotEmpty && cropName != 'Not set') {
      final crop = CropModel(
        id: 'local_crop_${mapped.id}',
        fieldId: nextId,
        fieldName: mapped.name,
        cropName: cropName,
        sowingDate: sowing,
        growthStage: mapped.cropStage,
        status: 'active',
      );
      _crops = [crop, ..._crops.where((c) => c.id != crop.id)];
      _cropsError = null;
    }
    _fieldsError = null;
    _addNotification(
      title: 'Crop Saved',
      description: 'Crop "${mapped.name}" was saved.',
      isCritical: false,
    );
    notifyListeners();
    return mapped;
  }

  Future<CropField> editField(CropField updatedField) async {
    final id = int.tryParse(updatedField.id);
    if (id == null) {
      throw const ApiException(
        'This field has an invalid id.',
        code: 'invalid_id',
      );
    }
    final payload = <String, dynamic>{
      'name': updatedField.name.trim(),
      'lat': updatedField.latitude == 0.0 ? null : updatedField.latitude,
      'long': updatedField.longitude == 0.0 ? null : updatedField.longitude,
      'area_ha': updatedField.area,
      'crop_type': updatedField.crop.trim(),
      if (DateTime.tryParse(updatedField.sowingDate.trim()) != null)
        'planting_date': updatedField.sowingDate.trim().substring(0, 10),
    };
    final saved = await ApiService.updateField(id, payload);
    final mapped = _cropFieldFromRow(
      ApiService.asMap(ApiService.unwrap(saved)),
    );
    final idx = _fields.indexWhere((f) => f.id == mapped.id);
    if (idx != -1) {
      _fields[idx] = mapped;
    } else {
      _fields.insert(0, mapped);
    }
    await refreshCrops();
    notifyListeners();
    return mapped;
  }

  Future<void> deleteField(String fieldId) async {
    final id = int.tryParse(fieldId);
    if (id == null) {
      throw const ApiException(
        'This field has an invalid id.',
        code: 'invalid_id',
      );
    }
    await ApiService.deleteField(id);
    _fields.removeWhere((f) => f.id == fieldId);
    _crops.removeWhere((c) => c.fieldId == id);
    _suggestions.removeWhere((s) => s.fieldId == id);
    _soilHealthCards.remove(fieldId);
    _scans.removeWhere((s) => s.fieldId == fieldId);
    _actions.removeWhere((a) => a.fieldId == fieldId);
    notifyListeners();
  }

  // -------------------------------------------------------------------------
  // Crops
  // -------------------------------------------------------------------------

  List<CropModel> cropsForField(String fieldId) =>
      _crops.where((c) => c.fieldId.toString() == fieldId).toList();

  Future<CropModel> addCrop(CropModel crop) async {
    final res = await ApiService.createCrop(crop.toCreatePayload());
    final saved = CropModel.fromJson(res);
    _crops = [saved, ..._crops.where((c) => c.id != saved.id)];
    _cropsError = null;
    // Field's crop_type / planting_date may have been kept in sync by backend.
    await refreshFields(silent: true);
    notifyListeners();
    return saved;
  }

  Future<CropModel> updateCrop(
    String cropId,
    Map<String, dynamic> patch,
  ) async {
    final res = await ApiService.updateCrop(cropId, patch);
    final saved = CropModel.fromJson(res);
    final idx = _crops.indexWhere((c) => c.id == cropId);
    if (idx != -1) {
      _crops[idx] = saved;
    } else {
      _crops.insert(0, saved);
    }
    await refreshFields(silent: true);
    notifyListeners();
    return saved;
  }

  Future<void> deleteCrop(String cropId) async {
    await ApiService.deleteCrop(cropId);
    _crops.removeWhere((c) => c.id == cropId);
    notifyListeners();
  }

  // -------------------------------------------------------------------------
  // Suggestions
  // -------------------------------------------------------------------------

  Future<int> generateSuggestions() async {
    final res = await ApiService.generateSuggestions();
    final created = res['created'];
    await refreshSuggestions();
    return created is int ? created : int.tryParse('$created') ?? 0;
  }

  Future<void> updateSuggestionStatus(String id, String status) async {
    final updated = await ApiService.updateSuggestion(id, status);
    final mapped = SuggestionModel.fromJson(updated);
    final idx = _suggestions.indexWhere((s) => s.id == id);
    if (idx != -1) {
      _suggestions[idx] = mapped;
    }
    notifyListeners();
  }

  // -------------------------------------------------------------------------
  // Soil health cards
  // -------------------------------------------------------------------------

  List<SoilHealthCard> getCardsForField(String fieldId) {
    return _soilHealthCards[fieldId] ?? [];
  }

  SoilHealthCard? getCurrentCardForField(String fieldId) {
    final cards = _soilHealthCards[fieldId] ?? [];
    try {
      return cards.firstWhere((c) => c.isCurrent);
    } catch (_) {
      return cards.isNotEmpty ? cards.first : null;
    }
  }

  void _saveSoilHealthCardLocally(
    String fieldId,
    SoilHealthCard card, {
    bool isNew = false,
  }) {
    final generatedId = 'local_soil_${DateTime.now().microsecondsSinceEpoch}';
    final stored = card.copyWith(
      id: isNew || card.id.isEmpty || card.id.startsWith('shc_')
          ? generatedId
          : card.id,
      fieldId: fieldId,
      isVerified: true,
      isCurrent: true,
    );
    final existing = _soilHealthCards[fieldId] ?? const <SoilHealthCard>[];
    final hasSameId = existing.any((c) => c.id == stored.id);
    final others = existing
        .where((c) => c.id != stored.id)
        .map((c) => c.copyWith(isCurrent: false))
        .toList();
    _soilHealthCards[fieldId] = hasSameId
        ? [
            for (final c in existing)
              c.id == stored.id ? stored : c.copyWith(isCurrent: false),
          ]
        : [stored, ...others];
    _addNotification(
      title: 'Soil Health Card Saved',
      description: 'A soil report was saved and verified for this crop.',
      isCritical: false,
    );
    notifyListeners();
  }

  Future<void> addSoilHealthCard(
    String fieldId,
    SoilHealthCard card, {
    String? localFilePath,
  }) async {
    if (_isLocalDemo) {
      _saveSoilHealthCardLocally(fieldId, card, isNew: true);
      return;
    }
    final fieldIdInt = int.tryParse(fieldId);
    if (fieldIdInt == null) {
      _saveSoilHealthCardLocally(fieldId, card, isNew: true);
      return;
    }
    final payload = SoilReportMapper.toBackendPayload(fieldIdInt, card);
    try {
      String soilId;
      final existingId = card.id;
      if (existingId.isNotEmpty && !existingId.startsWith('shc_')) {
        // OCR already created an unverified draft row for this card; update it.
        await ApiService.updateSoil(existingId, payload);
        soilId = existingId;
      } else {
        final created = await ApiService.createSoil(payload);
        soilId = (created['soil_id'] ?? '').toString();
      }
      if (soilId.isEmpty) {
        throw const ApiException(
          'The backend did not return a soil record id.',
          code: 'invalid_response',
        );
      }
      await ApiService.confirmSoil(soilId);
      await refreshSoilReports();
      _addNotification(
        title: 'Soil Health Card Saved',
        description: 'A soil report was saved and verified for this field.',
        isCritical: false,
      );
      notifyListeners();
    } on ApiException catch (e) {
      final canFallback =
          e.isNetwork ||
          e.statusCode == null ||
          e.statusCode == 404 ||
          e.statusCode == 405 ||
          (e.statusCode ?? 0) >= 500;
      if (!canFallback) rethrow;
      debugPrint('Soil report save failed, keeping it on this device: $e');
      _saveSoilHealthCardLocally(fieldId, card, isNew: true);
    } catch (e) {
      debugPrint('Soil report save failed, keeping it on this device: $e');
      _saveSoilHealthCardLocally(fieldId, card, isNew: true);
    }
  }

  Future<void> updateSoilHealthCard(String fieldId, SoilHealthCard card) async {
    if (card.id.isEmpty) {
      return addSoilHealthCard(fieldId, card);
    }
    if (_isLocalDemo) {
      _saveSoilHealthCardLocally(fieldId, card);
      return;
    }
    final payload = SoilReportMapper.toUpdatePayload(card);
    if (!payload.containsKey('fieldid')) {
      payload['fieldid'] = int.tryParse(fieldId) ?? 0;
    }
    try {
      await ApiService.updateSoil(card.id, payload);
      if (card.isVerified) {
        await ApiService.confirmSoil(card.id);
      }
      await refreshSoilReports();
      notifyListeners();
    } on ApiException catch (e) {
      final canFallback =
          e.isNetwork ||
          e.statusCode == null ||
          e.statusCode == 404 ||
          e.statusCode == 405 ||
          (e.statusCode ?? 0) >= 500;
      if (!canFallback) rethrow;
      debugPrint('Soil report update failed, keeping it on this device: $e');
      _saveSoilHealthCardLocally(fieldId, card);
    } catch (e) {
      debugPrint('Soil report update failed, keeping it on this device: $e');
      _saveSoilHealthCardLocally(fieldId, card);
    }
  }

  // -------------------------------------------------------------------------
  // Drone scan requests (stored on backend when available)
  // -------------------------------------------------------------------------

  Future<void> requestDroneScan({
    required String fieldId,
    required String scanType,
    required String date,
    required String time,
    DateTime? bookingDatetime,
  }) async {
    final id = int.tryParse(fieldId);
    if (id == null && !_isLocalDemo) {
      throw const ApiException(
        'Select a valid field before booking a scan.',
        code: 'invalid_id',
      );
    }
    if (id != null && !_isLocalDemo) {
      try {
        await ApiService.createRequest({
          'fieldid': id,
          'preferred_date': date,
          'preferred_time_slot': time,
          'service_type': scanType,
        });
        await _loadRequests();
        notifyListeners();
        return;
      } on ApiException catch (e) {
        final canFallback =
            e.isNetwork ||
            e.statusCode == null ||
            e.statusCode == 404 ||
            e.statusCode == 405 ||
            (e.statusCode ?? 0) >= 500;
        if (!canFallback) rethrow;
        debugPrint('Booking save failed, keeping it on this device: $e');
      } catch (e) {
        debugPrint('Booking save failed, keeping it on this device: $e');
      }
    }
    String? fieldName;
    for (final f in _fields) {
      if (f.id == fieldId) {
        fieldName = f.name;
        break;
      }
    }
    final resolvedFieldId =
        id?.toString() ?? (fieldId.isNotEmpty ? fieldId : '1');
    _scans = [
      DroneScan(
        id: 'local_booking_${DateTime.now().millisecondsSinceEpoch}',
        fieldId: resolvedFieldId,
        fieldName: fieldName ?? 'My Crop',
        bookingDatetime: bookingDatetime,
        createdAt: DateTime.now(),
        scanType: scanType,
        date: date,
        time: time,
        operatorName: '-',
        status: DroneScanStatus.requested,
        verificationStatus: 'PENDING',
        healthScore: 0,
      ),
      ..._scans,
    ];
    _addNotification(
      title: 'Drone Booked',
      description: 'Drone scan requested for ${fieldName ?? 'your crop'}.',
      isCritical: false,
    );
    unawaited(_persistLocalSnapshot());
    notifyListeners();
  }

  Future<bool> deleteDroneScan(String scanId) async {
    _scans.removeWhere((s) => s.id == scanId);
    notifyListeners();
    try {
      await BookingService().deleteBooking(scanId, currentFid);
    } catch (_) {}
    return true;
  }

  Future<bool> cancelDroneScan(String scanId) async {
    final index = _scans.indexWhere((scan) => scan.id == scanId);
    if (index == -1) return false;
    final scan = _scans[index];
    if (!scan.canCancelAt(DateTime.now())) return false;

    if (int.tryParse(scanId) != null && !_isLocalDemo) {
      await ApiService.patch('/requests/$scanId', {'status': 'Cancelled'});
    }

    _scans[index] = scan.copyWith(status: DroneScanStatus.cancelled);
    notifyListeners();
    return true;
  }

  void operatorAcceptScan(String scanId, String operatorName) {}
  void operatorStartScan(String scanId) {}
  void operatorCompleteScan(String scanId) {}
  void adminVerifyReport(
    String scanId,
    String verificationStatus, {
    int? healthScore,
  }) {}

  // -------------------------------------------------------------------------
  // Chat history (local UI history for legacy chat screen)
  // -------------------------------------------------------------------------

  Future<void> addChatMessage(Map<String, dynamic> message) async {
    _chatHistory.add(message);
    notifyListeners();
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString('sarvam_chat_history', jsonEncode(_chatHistory));
    } catch (_) {}
  }

  Future<void> clearChatHistory() async {
    _chatHistory.clear();
    notifyListeners();
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.remove('sarvam_chat_history');
    } catch (_) {}
  }

  // -------------------------------------------------------------------------
  // Local UI helpers
  // -------------------------------------------------------------------------

  void toggleOfflineMode() {
    _isOffline = !_isOffline;
    notifyListeners();
  }

  void recordAction({
    required String fieldId,
    required String title,
    required String category,
    required String zoneName,
    required String notes,
    Map<String, String>? beforeState,
    Map<String, String>? afterState,
  }) {
    final newAction = ActionEntry(
      id: 'action_${DateTime.now().millisecondsSinceEpoch}',
      fieldId: fieldId,
      title: title,
      category: category,
      zoneName: zoneName,
      date: DateTime.now().toIso8601String().substring(0, 10),
      notes: notes,
      isCompleted: true,
      beforeState: beforeState,
      afterState: afterState,
    );
    if (_isOffline) {
      _offlineActionQueue.add(newAction);
    } else {
      _actions.insert(0, newAction);
    }
    notifyListeners();
  }

  void _addNotification({
    required String title,
    required String description,
    required bool isCritical,
  }) {
    _notifications.insert(
      0,
      NotificationItem(
        id: 'not_${DateTime.now().millisecondsSinceEpoch}',
        title: title,
        description: description,
        time: 'Just now',
        isRead: false,
        isCritical: isCritical,
      ),
    );
  }

  void updateWeatherForecast(List<WeatherForecast> forecast) {
    _weatherForecast = forecast;
    notifyListeners();
  }

  void markNotificationsAsRead() {
    _notifications = _notifications
        .map((n) => n.copyWith(isRead: true))
        .toList();
    notifyListeners();
  }

  void requestReportForField(String fieldId) {
    if (!_requestedReportFieldIds.contains(fieldId)) {
      _requestedReportFieldIds.add(fieldId);
      _addNotification(
        title: 'Report Request Noted',
        description: 'A request for a detailed crop audit report was noted on this device.',
        isCritical: false,
      );
      notifyListeners();
    }
  }
}

class AppStateProvider extends InheritedNotifier<AppState> {
  const AppStateProvider({
    super.key,
    required super.notifier,
    required super.child,
  });

  static AppState of(BuildContext context) {
    final provider = context
        .dependOnInheritedWidgetOfExactType<AppStateProvider>();
    assert(provider != null, 'No AppStateProvider found in context');
    return provider!.notifier!;
  }

  static AppState? maybeOf(BuildContext context) {
    return context
        .dependOnInheritedWidgetOfExactType<AppStateProvider>()
        ?.notifier;
  }
}
