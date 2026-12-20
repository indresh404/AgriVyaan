import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/backend_models.dart';
import '../models/models.dart';
import '../models/soil_health_card.dart';
import 'api_service.dart';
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
      final token = await ApiService.getAccessToken();
      if (token != null && token.isNotEmpty) {
        try {
          final me = await ApiService.me();
          _applyUser(me);
          _isLoggedIn = true;
          _needsProfileSetup = false;
          await _loadBackendData();
        } catch (e) {
          debugPrint('Session restore failed: $e');
          if (e is ApiException && e.isUnauthorized) {
            await ApiService.clearTokens();
          }
          _isLoggedIn = false;
          _currentProfile = null;
        }
      }
    } catch (e) {
      debugPrint('Bootstrap error: $e');
    } finally {
      _isSessionReady = true;
      notifyListeners();
    }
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
      _isLoggedIn = true;
      _needsProfileSetup = false;
      await _persistLanguage(_currentLanguage);
      await _loadBackendData();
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
      _isLoggedIn = true;
      _needsProfileSetup = false;
      await _persistLanguage(_currentLanguage);
      await _loadBackendData();
    } finally {
      _isLoadingAuth = false;
      notifyListeners();
    }
  }

  // -------------------------------------------------------------------------
  // Legacy auth-screen compatibility (phone -> OTP -> profile onboarding)
  // -------------------------------------------------------------------------

  String? _pendingOtp;

  /// The restored 6-digit OTP screen is a UI flow over the backend's
  /// phone + PIN auth. Sending a code is a no-op; verification maps the code
  /// to the backend login (and stores it as the PIN for new registrations).
  Future<void> sendOtpToPhone(String phone) async {
    // No SMS provider is required. The backend's OTP_PROVIDER=none mode
    // accepts the universal code 123456 for existing accounts.
  }

  Future<bool> verifyOtpToken(String phone, String otp) async {
    final normalizedPhone = phone.trim();
    final code = otp.trim();
    _pendingOtp = code;
    try {
      await loginWithBackend(phone: normalizedPhone, pin: code);
      _pendingOtp = null;
      return true;
    } on ApiException catch (e) {
      if (e.statusCode != 401) rethrow;
      // Dev/OTP mode fallback: accept the universal code 123456 when the
      // user typed a different 6-digit OTP.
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
    await registerWithBackend(
      name: profile.name.trim().isEmpty ? 'Farmer' : profile.name.trim(),
      phone: profile.phone.trim(),
      pin: pin,
      village: parts.isNotEmpty ? parts[0] : null,
      district: parts.length > 1 ? parts[1] : null,
      state: parts.length > 2 ? parts.sublist(2).join(', ') : null,
    );
    _pendingOtp = null;
  }

  Future<void> loginDemo(FarmerProfile profile) async {
    const demoPhone = '9876543210';
    const demoPin = '123456';
    try {
      await loginWithBackend(phone: demoPhone, pin: demoPin);
    } on ApiException catch (e) {
      if (e.statusCode != 401) rethrow;
      try {
        await registerWithBackend(
          name: profile.name,
          phone: demoPhone,
          pin: demoPin,
          village: 'Wardha',
          district: 'Maharashtra',
          state: 'Maharashtra',
        );
      } on ApiException catch (registerError) {
        if (registerError.statusCode != 409) rethrow;
        await loginWithBackend(phone: demoPhone, pin: demoPin);
      }
    }
  }

  Future<void> logout() async {
    await ApiService.clearTokens();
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
        ApiService.health().then<Map<String, dynamic>?>((v) => v).catchError((e) {
          return null;
        }),
        ApiService.healthDatabase().then<Map<String, dynamic>?>((v) => v).catchError((e) {
          return {
            'status': 'unreachable',
            'message': _messageOf(e),
          };
        }),
        ApiService.healthConfig().then<Map<String, dynamic>?>((v) => v).catchError((e) {
          return null;
        }),
      ]);
      _health = results[0];
      _dbHealth = results[1];
      _configHealth = results[2];
      if (_health == null) {
        _healthError = _dbHealth?['message']?.toString() ??
            'Could not reach the backend.';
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
    if (_isLoggedIn) {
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
    final saved = await ApiService.createField(payload);
    final mapped = _cropFieldFromRow(ApiService.asMap(ApiService.unwrap(saved)));
    _fields = [mapped, ..._fields.where((f) => f.id != mapped.id)];
    _fieldsError = null;
    _addNotification(
      title: 'Field Saved',
      description: 'Field "${mapped.name}" was saved to the backend.',
      isCritical: false,
    );
    notifyListeners();
    return mapped;
  }

  Future<CropField> editField(CropField updatedField) async {
    final id = int.tryParse(updatedField.id);
    if (id == null) {
      throw const ApiException('This field has an invalid id.', code: 'invalid_id');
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
    final mapped = _cropFieldFromRow(ApiService.asMap(ApiService.unwrap(saved)));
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
      throw const ApiException('This field has an invalid id.', code: 'invalid_id');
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

  Future<CropModel> updateCrop(String cropId, Map<String, dynamic> patch) async {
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

  Future<void> addSoilHealthCard(
    String fieldId,
    SoilHealthCard card, {
    String? localFilePath,
  }) async {
    final fieldIdInt = int.tryParse(fieldId);
    if (fieldIdInt == null) {
      throw const ApiException('This field has an invalid id.', code: 'invalid_id');
    }
    final payload = SoilReportMapper.toBackendPayload(fieldIdInt, card);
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
      throw const ApiException('The backend did not return a soil record id.', code: 'invalid_response');
    }
    await ApiService.confirmSoil(soilId);
    await refreshSoilReports();
    _addNotification(
      title: 'Soil Health Card Saved',
      description: 'A soil report was saved and verified for this field.',
      isCritical: false,
    );
    notifyListeners();
  }

  Future<void> updateSoilHealthCard(String fieldId, SoilHealthCard card) async {
    if (card.id.isEmpty) {
      return addSoilHealthCard(fieldId, card);
    }
    final payload = SoilReportMapper.toUpdatePayload(card);
    if (!payload.containsKey('fieldid')) {
      payload['fieldid'] = int.tryParse(fieldId) ?? 0;
    }
    await ApiService.updateSoil(card.id, payload);
    if (card.isVerified) {
      await ApiService.confirmSoil(card.id);
    }
    await refreshSoilReports();
    notifyListeners();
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
    if (id == null) {
      throw const ApiException('Select a valid field before booking a scan.', code: 'invalid_id');
    }
    await ApiService.createRequest({
      'fieldid': id,
      'preferred_date': date,
      'preferred_time_slot': time,
      'service_type': scanType,
    });
    await _loadRequests();
    notifyListeners();
  }

  Future<bool> cancelDroneScan(String scanId) async {
    // Cancellation is not exposed by the backend yet; report honestly.
    return false;
  }

  void operatorAcceptScan(String scanId, String operatorName) {}
  void operatorStartScan(String scanId) {}
  void operatorCompleteScan(String scanId) {}
  void adminVerifyReport(String scanId, String verificationStatus, {int? healthScore}) {}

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
    _notifications = _notifications.map((n) => n.copyWith(isRead: true)).toList();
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
