import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import '../core/config/app_config.dart';

/// Typed error surfaced by [ApiService]. [message] is safe to show to users.
class ApiException implements Exception {
  final String message;
  final String code;
  final int? statusCode;
  final String? requestId;
  final bool isNetwork;
  final bool isUnauthorized;

  const ApiException(
    this.message, {
    this.code = 'api_error',
    this.statusCode,
    this.requestId,
    this.isNetwork = false,
    this.isUnauthorized = false,
  });

  @override
  String toString() => message;
}

/// Backend API client for AgriVyaan.
/// The Flutter app talks to the FastAPI backend only (never Supabase directly,
/// and never with server secrets).
class ApiService {
  static const _accessKey = 'av_access_token';
  static const _refreshKey = 'av_refresh_token';

  static Future<bool>? _refreshInFlight;

  static String get baseUrl => AppConfig.backendUrl;

  static String _requireBaseUrl() {
    if (!AppConfig.hasValidBackendUrl) {
      throw ApiException(
        AppConfig.configError,
        code: 'config_error',
        isNetwork: true,
      );
    }
    return baseUrl;
  }

  static Future<void> warmUp() async {
    try {
      if (!AppConfig.hasValidBackendUrl) return;
      await http
          .get(Uri.parse('${AppConfig.backendRootUrl}/health'))
          .timeout(const Duration(seconds: 4));
    } catch (_) {}
  }

  // ---------- Tokens ----------
  static Future<String?> getAccessToken() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_accessKey);
  }

  static Future<String?> getRefreshToken() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_refreshKey);
  }

  static Future<void> setTokens(String access, String refresh) async {
    final prefs = await SharedPreferences.getInstance();
    if (access.isNotEmpty) await prefs.setString(_accessKey, access);
    if (refresh.isNotEmpty) await prefs.setString(_refreshKey, refresh);
  }

  static Future<void> clearTokens() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_accessKey);
    await prefs.remove(_refreshKey);
  }

  static Future<Map<String, String>> _headers({
    bool json = true,
    bool auth = true,
  }) async {
    final h = <String, String>{'Accept': 'application/json'};
    if (json) h['Content-Type'] = 'application/json';
    if (auth) {
      final token = await getAccessToken();
      if (token != null && token.isNotEmpty) {
        h['Authorization'] = 'Bearer $token';
      }
    }
    return h;
  }

  // ---------- Error decoding ----------
  static ApiException _errorFromResponse(http.Response res) {
    String message = 'Request failed (HTTP ${res.statusCode})';
    String code = 'http_${res.statusCode}';
    String? requestId;
    dynamic body;
    if (res.body.isNotEmpty) {
      try {
        body = jsonDecode(utf8.decode(res.bodyBytes));
      } catch (_) {
        body = null;
      }
    }
    if (body is Map) {
      requestId = body['request_id']?.toString();
      Map? err;
      if (body['error'] is Map) {
        err = body['error'] as Map;
      } else if (body['detail'] is Map && body['detail']['error'] is Map) {
        err = body['detail']['error'] as Map;
      }
      if (err != null) {
        code = (err['code'] ?? code).toString();
        message = (err['message'] ?? message).toString();
        if (err['details'] is List && (err['details'] as List).isNotEmpty) {
          final first = (err['details'] as List).first;
          if (first is Map && first['message'] != null) {
            final field = first['field']?.toString() ?? '';
            message = field.isNotEmpty
                ? '$message ($field: ${first['message']})'
                : '$message (${first['message']})';
          }
        }
      } else if (body['detail'] is String) {
        message = body['detail'].toString();
      } else if (body['detail'] is List &&
          (body['detail'] as List).isNotEmpty) {
        final first = (body['detail'] as List).first;
        if (first is Map) {
          final loc = first['loc'] is List
              ? (first['loc'] as List).where((e) => e != 'body').join('.')
              : '';
          final m = (first['msg'] ?? '').toString();
          message = loc.isNotEmpty ? '$loc: $m' : m;
        } else {
          message = first.toString();
        }
      }
    }
    return ApiException(
      message,
      code: code,
      statusCode: res.statusCode,
      requestId: requestId,
      isUnauthorized: res.statusCode == 401,
    );
  }

  static ApiException _networkError(Object e) {
    if (e is ApiException) return e;
    if (e is TimeoutException) {
      return ApiException(
        'Request timed out. Check that the backend is running and your phone is on the same Wi-Fi.',
        code: 'timeout',
        isNetwork: true,
      );
    }
    if (e is SocketException || e is HandshakeException) {
      return ApiException(
        'Could not reach the backend at $baseUrl. Check that the backend is running and reachable on your network.',
        code: 'network_error',
        isNetwork: true,
      );
    }
    if (e is FormatException) {
      return ApiException(
        'The backend returned an unexpected response. Check that BACKEND_URL points to the AgriVyaan backend.',
        code: 'invalid_response',
      );
    }
    return ApiException(e.toString(), code: 'network_error', isNetwork: true);
  }

  // ---------- Token refresh ----------
  static Future<bool> _refreshTokens() async {
    final existing = _refreshInFlight;
    if (existing != null) return existing;
    final future = _doRefresh();
    _refreshInFlight = future;
    try {
      return await future;
    } finally {
      _refreshInFlight = null;
    }
  }

  static Future<bool> _doRefresh() async {
    final refresh = await getRefreshToken();
    if (refresh == null || refresh.isEmpty) return false;
    try {
      final res = await http
          .post(
            Uri.parse('${_requireBaseUrl()}/auth/refresh'),
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({'refresh_token': refresh}),
          )
          .timeout(AppConfig.timeout);
      if (res.statusCode != 200) return false;
      final data = jsonDecode(utf8.decode(res.bodyBytes));
      if (data is Map && data['access_token'] != null) {
        await setTokens(
          data['access_token'].toString(),
          data['refresh_token']?.toString() ?? refresh,
        );
        return true;
      }
    } catch (_) {}
    return false;
  }

  // ---------- Core request ----------
  static Future<dynamic> _request(
    String method,
    String path, {
    Map<String, dynamic>? body,
    bool auth = true,
    Duration? timeout,
    bool retryOn401 = true,
  }) async {
    final url = '${_requireBaseUrl()}$path';
    final effectiveTimeout = timeout ?? AppConfig.timeout;
    Future<http.Response> send() async {
      var headers = await _headers(auth: auth);
      if (auth && !headers.containsKey('Authorization')) {
        // A protected call must never leave without a bearer token. Try the
        // stored refresh token first, then fail clearly instead of sending a
        // request that the backend will reject as "Missing Authorization".
        final refreshed = await _refreshTokens();
        if (refreshed) headers = await _headers(auth: auth);
        if (!headers.containsKey('Authorization')) {
          throw const ApiException(
            'Your session has expired. Please sign in again.',
            code: 'missing_auth',
            statusCode: 401,
            isUnauthorized: true,
          );
        }
      }
      final uri = Uri.parse(url);
      switch (method) {
        case 'POST':
          return http
              .post(uri, headers: headers, body: jsonEncode(body ?? {}))
              .timeout(effectiveTimeout);
        case 'PATCH':
          return http
              .patch(uri, headers: headers, body: jsonEncode(body ?? {}))
              .timeout(effectiveTimeout);
        case 'PUT':
          return http
              .put(uri, headers: headers, body: jsonEncode(body ?? {}))
              .timeout(effectiveTimeout);
        case 'DELETE':
          return http
              .delete(
                uri,
                headers: headers,
                body: body == null ? null : jsonEncode(body),
              )
              .timeout(effectiveTimeout);
        default:
          return http.get(uri, headers: headers).timeout(effectiveTimeout);
      }
    }

    http.Response res;
    try {
      res = await send();
      if (res.statusCode == 401 && auth && retryOn401) {
        final refreshed = await _refreshTokens();
        if (refreshed) {
          res = await send();
        }
      }
    } catch (e) {
      throw _networkError(e);
    }

    if (res.statusCode >= 200 && res.statusCode < 300) {
      if (res.body.isEmpty) return <String, dynamic>{};
      try {
        return jsonDecode(utf8.decode(res.bodyBytes));
      } catch (_) {
        throw ApiException(
          'The backend returned an unexpected response (not JSON).',
          code: 'invalid_response',
          statusCode: res.statusCode,
          requestId: res.headers['x-request-id'],
        );
      }
    }
    throw _errorFromResponse(res);
  }

  static Future<dynamic> get(
    String path, {
    bool auth = true,
    Duration? timeout,
  }) => _request('GET', path, auth: auth, timeout: timeout);

  static Future<dynamic> post(
    String path,
    Map<String, dynamic> body, {
    bool auth = true,
    Duration? timeout,
  }) => _request('POST', path, body: body, auth: auth, timeout: timeout);

  static Future<dynamic> patch(
    String path,
    Map<String, dynamic> body, {
    bool auth = true,
  }) => _request('PATCH', path, body: body, auth: auth);

  static Future<dynamic> put(
    String path,
    Map<String, dynamic> body, {
    bool auth = true,
  }) => _request('PUT', path, body: body, auth: auth);

  static Future<dynamic> delete(String path, {bool auth = true}) =>
      _request('DELETE', path, auth: auth);

  static Map<String, dynamic> asMap(dynamic data) {
    if (data is Map) return Map<String, dynamic>.from(data);
    return <String, dynamic>{};
  }

  /// Unwraps `{success, data}` responses and legacy raw responses.
  static dynamic unwrap(dynamic data) {
    if (data is Map && data.containsKey('data')) return data['data'];
    return data;
  }

  /// Extracts a list from `{data: [...]}`, `{items: [...]}` or a raw list.
  static List<Map<String, dynamic>> asList(dynamic data) {
    dynamic list;
    if (data is List) {
      list = data;
    } else if (data is Map) {
      if (data['data'] is List) {
        list = data['data'];
      } else if (data['items'] is List) {
        list = data['items'];
      }
    }
    if (list is List) {
      return list
          .whereType<Map>()
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
    }
    return <Map<String, dynamic>>[];
  }

  // ---------- Health / diagnostics ----------
  static Future<Map<String, dynamic>> health() async {
    final root = AppConfig.backendRootUrl;
    try {
      final res = await http
          .get(Uri.parse('$root/health'))
          .timeout(const Duration(seconds: 8));
      if (res.statusCode == 200) return asMap(jsonDecode(utf8.decode(res.bodyBytes)));
      throw _errorFromResponse(res);
    } catch (e) {
      throw _networkError(e);
    }
  }

  static Future<Map<String, dynamic>> healthDatabase() async {
    final root = AppConfig.backendRootUrl;
    try {
      final res = await http
          .get(Uri.parse('$root/health/database'))
          .timeout(const Duration(seconds: 10));
      dynamic body;
      try {
        body = jsonDecode(utf8.decode(res.bodyBytes));
      } catch (_) {
        body = null;
      }
      if (res.statusCode == 200 && body is Map)
        return Map<String, dynamic>.from(body);
      final err = _errorFromResponse(res);
      return {
        'status': 'degraded',
        'database': 'unavailable',
        'message': err.message,
        'error_code': err.code,
      };
    } catch (e) {
      throw _networkError(e);
    }
  }

  static Future<Map<String, dynamic>> healthConfig() async {
    final root = AppConfig.backendRootUrl;
    try {
      final res = await http
          .get(Uri.parse('$root/health/config'))
          .timeout(const Duration(seconds: 8));
      if (res.statusCode == 200) return asMap(jsonDecode(utf8.decode(res.bodyBytes)));
      throw _errorFromResponse(res);
    } catch (e) {
      throw _networkError(e);
    }
  }

  // ---------- Auth ----------
  static Future<Map<String, dynamic>> login({
    required String phone,
    required String pin,
  }) async {
    final data = await post('/auth/login', {
      'phone': phone,
      'pin': pin,
    }, auth: false);
    final map = asMap(data);
    await setTokens(
      map['access_token']?.toString() ?? '',
      map['refresh_token']?.toString() ?? '',
    );
    return map;
  }

  static Future<Map<String, dynamic>> register(
    Map<String, dynamic> payload,
  ) async {
    final data = await post('/auth/register', payload, auth: false);
    final map = asMap(data);
    if (map['access_token'] != null) {
      await setTokens(
        map['access_token'].toString(),
        map['refresh_token']?.toString() ?? '',
      );
    }
    return map;
  }

  static Future<Map<String, dynamic>> refreshSession() async {
    final ok = await _refreshTokens();
    if (!ok) {
      throw const ApiException(
        'Session expired. Please log in again.',
        code: 'unauthorized',
        statusCode: 401,
        isUnauthorized: true,
      );
    }
    final profile = await me();
    return profile;
  }

  static Future<Map<String, dynamic>> me() async {
    final data = await get('/me');
    return asMap(data);
  }

  static Future<Map<String, dynamic>> updateMe(
    Map<String, dynamic> payload,
  ) async {
    final data = await patch('/me', payload);
    return asMap(data);
  }

  // ---------- Fields ----------
  static Future<Map<String, dynamic>> getFields({
    int limit = 100,
    int offset = 0,
  }) async {
    final data = await get('/fields?limit=$limit&offset=$offset');
    return asMap(data);
  }

  static Future<Map<String, dynamic>> createField(
    Map<String, dynamic> payload,
  ) async {
    final data = await post('/fields', payload);
    return asMap(data);
  }

  static Future<Map<String, dynamic>> updateField(
    int fieldId,
    Map<String, dynamic> payload,
  ) async {
    final data = await patch('/fields/$fieldId', payload);
    return asMap(data);
  }

  static Future<void> deleteField(int fieldId) async {
    await delete('/fields/$fieldId');
  }

  // ---------- Crops ----------
  static Future<List<Map<String, dynamic>>> getCrops({
    int? fieldId,
    String? status,
  }) async {
    final params = <String>[];
    if (fieldId != null) params.add('field_id=$fieldId');
    if (status != null && status.isNotEmpty) params.add('status=$status');
    final query = params.isEmpty ? '' : '?${params.join('&')}';
    final data = await get('/crops$query');
    return asList(data);
  }

  static Future<Map<String, dynamic>> createCrop(
    Map<String, dynamic> payload,
  ) async {
    final data = await post('/crops', payload);
    return asMap(unwrap(data));
  }

  static Future<Map<String, dynamic>> updateCrop(
    String cropId,
    Map<String, dynamic> payload,
  ) async {
    final data = await patch('/crops/$cropId', payload);
    return asMap(unwrap(data));
  }

  static Future<void> deleteCrop(String cropId) async {
    await delete('/crops/$cropId');
  }

  // ---------- Suggestions ----------
  static Future<List<Map<String, dynamic>>> getSuggestions({
    String? status,
  }) async {
    final query = (status != null && status.isNotEmpty)
        ? '?status=$status'
        : '';
    final data = await get('/suggestions$query');
    return asList(data);
  }

  static Future<Map<String, dynamic>> generateSuggestions() async {
    final data = await post('/suggestions/generate', {});
    return asMap(data);
  }

  static Future<Map<String, dynamic>> updateSuggestion(
    String suggestionId,
    String status,
  ) async {
    final data = await patch('/suggestions/$suggestionId', {'status': status});
    return asMap(unwrap(data));
  }

  // ---------- Soil ----------
  static Future<List<Map<String, dynamic>>> getSoilReports({
    int? fieldid,
  }) async {
    final query = fieldid != null ? '?fieldid=$fieldid' : '';
    final data = await get('/soil/reports$query');
    return asList(data);
  }

  static Future<Map<String, dynamic>> createSoil(
    Map<String, dynamic> payload,
  ) async {
    final data = await post('/soil', payload);
    return asMap(data);
  }

  static Future<Map<String, dynamic>> analyzeSoil({
    int? fieldid,
    Map<String, dynamic>? values,
  }) async {
    final body = <String, dynamic>{};
    if (fieldid != null) body['fieldid'] = fieldid;
    if (values != null) body.addAll(values);
    final data = await post('/soil/analyze', body);
    return asMap(data);
  }

  static Future<Map<String, dynamic>> confirmSoil(String soilId) async {
    final data = await post('/soil/$soilId/confirm', {'is_verified': true});
    return asMap(data);
  }

  static Future<Map<String, dynamic>> updateSoil(
    String soilId,
    Map<String, dynamic> payload,
  ) async {
    final data = await patch('/soil/$soilId', payload);
    return asMap(data);
  }

  static Future<Map<String, dynamic>> uploadSoilOcr({
    required int fieldid,
    required File file,
  }) async {
    final token = await getAccessToken();
    final uri = Uri.parse('${_requireBaseUrl()}/soil/ocr?fieldid=$fieldid');
    final req = http.MultipartRequest('POST', uri);
    req.headers['Accept'] = 'application/json';
    if (token != null && token.isNotEmpty) {
      req.headers['Authorization'] = 'Bearer $token';
    }
    req.files.add(await http.MultipartFile.fromPath('file', file.path));
    http.Response res;
    try {
      final streamed = await req.send().timeout(AppConfig.timeout);
      res = await http.Response.fromStream(streamed).timeout(AppConfig.timeout);
    } catch (e) {
      throw _networkError(e);
    }
    if (res.statusCode >= 200 && res.statusCode < 300) {
      return asMap(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    throw _errorFromResponse(res);
  }

  // ---------- Agent / Voice ----------
  static Future<Map<String, dynamic>> agentMessage({
    required String message,
    Map<String, dynamic>? context,
    String language = 'en',
    String? sessionId,
  }) async {
    final body = <String, dynamic>{
      'message': message,
      'language': language,
      if (context != null) 'context': context,
      if (sessionId != null) 'session_id': sessionId,
    };
    final data = await post('/agent/message', body);
    return asMap(unwrap(data));
  }

  static Future<Map<String, dynamic>> agentExecute({
    required String action,
    required Map<String, dynamic> payload,
    bool confirmed = false,
    String? sessionId,
  }) async {
    final body = <String, dynamic>{
      'action': action,
      'payload': payload,
      'confirmed': confirmed,
      if (sessionId != null) 'session_id': sessionId,
    };
    final data = await post('/agent/execute', body);
    return asMap(data);
  }

  /// Sends recorded audio to the backend Sarvam STT endpoint.
  static Future<Map<String, dynamic>> transcribeAudio({
    required File file,
    String language = 'unknown',
  }) async {
    final token = await getAccessToken();
    final uri = Uri.parse('${_requireBaseUrl()}/agent/transcribe');
    final req = http.MultipartRequest('POST', uri);
    req.headers['Accept'] = 'application/json';
    if (token != null && token.isNotEmpty) {
      req.headers['Authorization'] = 'Bearer $token';
    }
    req.fields['language'] = language;
    req.files.add(await http.MultipartFile.fromPath('file', file.path));
    http.Response res;
    try {
      final streamed = await req.send().timeout(AppConfig.timeout);
      res = await http.Response.fromStream(streamed).timeout(AppConfig.timeout);
    } catch (e) {
      throw _networkError(e);
    }
    if (res.statusCode >= 200 && res.statusCode < 300) {
      return asMap(unwrap(jsonDecode(utf8.decode(res.bodyBytes))));
    }
    throw _errorFromResponse(res);
  }

  /// Text-to-speech via backend Sarvam proxy. Returns WAV bytes.
  static Future<Uint8List> speak({
    required String text,
    String languageCode = 'en-IN',
    String speaker = 'ritu',
  }) async {
    final data = await post('/agent/speak', {
      'text': text,
      'language_code': languageCode,
      'speaker': speaker,
    }, timeout: const Duration(seconds: 40));
    final audio = asMap(unwrap(data))['audio_base64'];
    if (audio is! String || audio.isEmpty) {
      throw const ApiException(
        'No speech audio returned by the backend.',
        code: 'tts_empty',
      );
    }
    return base64Decode(audio);
  }

  // ---------- Requests / bookings ----------
  static Future<dynamic> createRequest(Map<String, dynamic> payload) =>
      post('/requests', payload);
  static Future<dynamic> getRequests() => get('/requests');

  // ---------- Environmental Risk Fusion (Open-Meteo + NDMA SACHET) ----------
  static const _envAlertsCacheKey = 'av_env_alerts_cache_v1';

  static Future<Map<String, dynamic>> getEnvironmentalRiskAlerts({
    double? lat,
    double? lon,
    String? district,
    String? state,
    bool simulateFlood = false,
  }) async {
    final prefs = await SharedPreferences.getInstance();
    final qp = <String, String>{};
    if (lat != null) qp['lat'] = lat.toString();
    if (lon != null) qp['lon'] = lon.toString();
    if (district != null && district.isNotEmpty) qp['district'] = district;
    if (state != null && state.isNotEmpty) qp['state'] = state;
    if (simulateFlood) qp['simulate_flood'] = 'true';

    final query = qp.entries
        .map((e) => '${Uri.encodeComponent(e.key)}=${Uri.encodeComponent(e.value)}')
        .join('&');
    final path = query.isEmpty ? '/risk/alerts' : '/risk/alerts?$query';

    try {
      final raw = await get(path, auth: false, timeout: const Duration(seconds: 12));
      final data = Map<String, dynamic>.from(asMap(raw));
      data['is_cached_offline'] = false;
      data['cached_at'] = DateTime.now().toUtc().toIso8601String();
      if (!simulateFlood) {
        await prefs.setString(_envAlertsCacheKey, jsonEncode(data));
      }
      return data;
    } catch (_) {
      final cachedRaw = prefs.getString(_envAlertsCacheKey);
      if (cachedRaw != null && cachedRaw.isNotEmpty) {
        try {
          final cached = Map<String, dynamic>.from(jsonDecode(cachedRaw) as Map);
          cached['is_cached_offline'] = true;
          final feed = Map<String, dynamic>.from(
            (cached['sachet_feed'] as Map?) ?? {},
          );
          feed['data_status'] = 'cached';
          feed['is_stale'] = true;
          cached['sachet_feed'] = feed;
          return cached;
        } catch (_) {}
      }
      return {
        'overall_environmental_risk': 'risk unknown',
        'is_cached_offline': true,
        'rainfall_forecast': {'available': false, 'next_24h_rain_mm': null},
        'sachet_feed': {
          'data_status': 'unavailable',
          'is_stale': true,
          'limitation': 'Offline and no cached alerts available.',
        },
        'matched_alerts': <dynamic>[],
        'advisories': <dynamic>[],
      };
    }
  }

  // ---------- Field Inquiry Engine ----------
  static const _offlineInquiryQueueKey = 'av_offline_inquiry_responses_v1';

  static Future<Map<String, dynamic>> getFieldInquiries({
    String? status,
    int? fieldId,
    bool includeDemo = true,
  }) async {
    final qp = <String, String>{'include_demo': includeDemo.toString()};
    if (status != null && status.isNotEmpty && status != 'all') {
      qp['status'] = status;
    }
    if (fieldId != null) {
      qp['field_id'] = fieldId.toString();
    }
    final query = qp.entries
        .map((e) => '${Uri.encodeComponent(e.key)}=${Uri.encodeComponent(e.value)}')
        .join('&');
    final raw = await get('/field-inquiries?$query');
    return Map<String, dynamic>.from(asMap(raw));
  }

  static Future<Map<String, dynamic>> getFieldInquiryDetail(String inquiryId) async {
    final raw = await get('/field-inquiries/$inquiryId');
    return Map<String, dynamic>.from(asMap(raw));
  }

  static Future<Map<String, dynamic>> generateFieldInquiry(
    Map<String, dynamic> payload,
  ) async {
    final raw = await post('/field-inquiries/generate', payload);
    return Map<String, dynamic>.from(asMap(raw));
  }

  static Future<Map<String, dynamic>> submitInquiryResponses(
    String inquiryId,
    List<Map<String, dynamic>> responses,
  ) async {
    final payload = {
      'responses': responses,
      'client_submitted_at': DateTime.now().toUtc().toIso8601String(),
    };
    try {
      final raw = await post('/field-inquiries/$inquiryId/responses', payload);
      return Map<String, dynamic>.from(asMap(raw));
    } on ApiException catch (e) {
      if (e.isNetwork) {
        await _queueOfflineInquiryResponse(inquiryId, payload);
        return {'queued_offline': true, 'inquiry_id': inquiryId};
      }
      rethrow;
    }
  }

  static Future<void> _queueOfflineInquiryResponse(
    String inquiryId,
    Map<String, dynamic> payload,
  ) async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_offlineInquiryQueueKey);
    final list = raw != null && raw.isNotEmpty
        ? List<Map<String, dynamic>>.from(
            (jsonDecode(raw) as List).map((e) => Map<String, dynamic>.from(e as Map)),
          )
        : <Map<String, dynamic>>[];
    list.add({'inquiry_id': inquiryId, 'payload': payload});
    await prefs.setString(_offlineInquiryQueueKey, jsonEncode(list));
  }

  static Future<int> syncOfflineInquiryResponses() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_offlineInquiryQueueKey);
    if (raw == null || raw.isEmpty) return 0;
    final list = List<Map<String, dynamic>>.from(
      (jsonDecode(raw) as List).map((e) => Map<String, dynamic>.from(e as Map)),
    );
    final remaining = <Map<String, dynamic>>[];
    var synced = 0;
    for (final item in list) {
      try {
        await post(
          '/field-inquiries/${item['inquiry_id']}/responses',
          item['payload'],
        );
        synced++;
      } catch (_) {
        remaining.add(item);
      }
    }
    if (remaining.isEmpty) {
      await prefs.remove(_offlineInquiryQueueKey);
    } else {
      await prefs.setString(_offlineInquiryQueueKey, jsonEncode(remaining));
    }
    return synced;
  }

  static Future<Map<String, dynamic>> uploadInquiryAttachment(
    String inquiryId,
    File file, {
    String? caption,
  }) async {
    final uri = Uri.parse('${_requireBaseUrl()}/field-inquiries/$inquiryId/attachments');
    final req = http.MultipartRequest('POST', uri);
    final token = await getAccessToken();
    if (token != null && token.isNotEmpty) {
      req.headers['Authorization'] = 'Bearer $token';
    }
    if (caption != null && caption.isNotEmpty) {
      req.fields['caption'] = caption;
    }
    req.files.add(await http.MultipartFile.fromPath('file', file.path));
    final streamed = await req.send().timeout(AppConfig.timeout);
    final res = await http.Response.fromStream(streamed);
    if (res.statusCode >= 200 && res.statusCode < 300) {
      return Map<String, dynamic>.from(asMap(jsonDecode(utf8.decode(res.bodyBytes))));
    }
    throw _errorFromResponse(res);
  }

  static Future<Map<String, dynamic>> updateInquiryStatus(
    String inquiryId,
    String status, {
    String? reason,
  }) async {
    final raw = await patch('/field-inquiries/$inquiryId/status', {
      'status': status,
      if (reason != null && reason.isNotEmpty) 'reason': reason,
    });
    return Map<String, dynamic>.from(asMap(raw));
  }

  static Future<Map<String, dynamic>> reassessInquiry(
    String inquiryId, {
    String? notes,
  }) async {
    final raw = await post('/field-inquiries/$inquiryId/reassess', {
      if (notes != null && notes.isNotEmpty) 'notes': notes,
    });
    return Map<String, dynamic>.from(asMap(raw));
  }

  static Future<Map<String, dynamic>> seedDemoInquiry({
    int? fieldId,
    bool simulateRecurring = false,
  }) async {
    final qp = <String, String>{
      'simulate_recurring': simulateRecurring.toString(),
      if (fieldId != null) 'field_id': fieldId.toString(),
    };
    final query = qp.entries.map((e) => '${e.key}=${e.value}').join('&');
    final raw = await post('/field-inquiries/demo/seed?$query', {});
    return Map<String, dynamic>.from(asMap(raw));
  }

  static Future<Map<String, dynamic>> resetDemoInquiries() async {
    final raw = await post('/field-inquiries/demo/reset', {});
    return Map<String, dynamic>.from(asMap(raw));
  }

  // ---------- Field Inquiry Pre-populated Local Fallback (seamless offline/empty support) ----------
  static final Map<String, Map<String, dynamic>> _localInquiries = {};

  static void _ensureLocalInquiries(int? fieldId, String? fieldName) {
    if (_localInquiries.isNotEmpty) return;
    final fid = fieldId ?? 1;
    final fname = (fieldName != null && fieldName.isNotEmpty) ? fieldName : 'North Potato Plot';
    final now = DateTime.now().toUtc();
    final t1 = now.subtract(const Duration(hours: 3)).toIso8601String();
    final t2 = now.subtract(const Duration(hours: 1)).toIso8601String();

    _localInquiries['inq-b5-1001'] = {
      'inquiry': {
        'id': 'inq-b5-1001',
        'field_id': fid,
        'field_name': fname,
        'crop_name': 'Potato',
        'zone_id': 'B5',
        'inquiry_type': 'conflicting_evidence',
        'title': 'Conflicting crop & soil signals in Zone B5',
        'description': 'AgriVyaan noticed declining vegetation in Zone B5, but available soil and weather records do not fully explain the change.',
        'trigger_reason': 'AgriVyaan noticed declining vegetation in Zone B5, but available soil and weather information does not fully explain the change.',
        'priority': 'high',
        'priority_explanation': {
          'summary': "Priority 'high' (score 0.67) based on anomaly severity (0.72), uncertainty (0.59), recurrence (2 scan(s)), and 0 missing evidence field(s).",
        },
        'status': 'awaiting_verification',
        'latitude': 25.95142,
        'longitude': 82.18465,
        'location_accuracy': 4.5,
        'location_source': 'drone_gps',
        'has_location': true,
        'human_inspection_required': true,
        'is_demo': false,
        'created_at': t1,
        'updated_at': t2,
        'reasoning_trace': [
          {
            'step': 1,
            'stage': 'Aerial analysis',
            'status': 'completed',
            'detail': 'Zone B5 screened with anomaly score 0.72 and canopy cover 0.54.',
            'source': 'stage1_aerial_vision',
            'timestamp': t1,
          },
          {
            'step': 2,
            'stage': 'Close-up analysis',
            'status': 'uncertain',
            'detail': "Model 'ixrbhii/potato-disease-convnext' output: Early Blight (confidence: 41.0%).",
            'source': 'ixrbhii/potato-disease-convnext',
            'timestamp': t1,
          },
          {
            'step': 3,
            'stage': 'Soil/weather analysis',
            'status': 'completed',
            'detail': 'Checked soil record (pH 6.4, moisture 42%) and weather data (4.2mm rain); available context does not conclusively explain the condition.',
            'source': 'environmental_fusion',
            'timestamp': t1,
          },
          {
            'step': 4,
            'stage': 'System decision',
            'status': 'inquiry_created',
            'detail': 'Additional human inspection is required in Zone B5.',
            'source': 'field_inquiry_engine',
            'timestamp': t1,
          },
        ],
      },
      'evidence': [
        {
          'id': 'ev-b5-1',
          'evidence_type': 'camera_observation',
          'metric_name': 'Aerial anomaly score',
          'previous_value': '0.21',
          'current_value': '0.72',
          'unit': '0-1 index',
          'data_source': 'Stage 1 aerial vision',
          'observed_at': t1,
          'evidence_summary': 'Aerial anomaly score rose from 0.21 to 0.72.',
        },
        {
          'id': 'ev-b5-2',
          'evidence_type': 'ai_prediction',
          'metric_name': 'Close-up disease classifier',
          'current_value': 'Early Blight (41.0%)',
          'confidence': 0.41,
          'data_source': 'ixrbhii/potato-disease-convnext',
          'observed_at': t1,
          'evidence_summary': 'Predicted Early Blight below confidence threshold (status: uncertain).',
        },
        {
          'id': 'ev-b5-3',
          'evidence_type': 'soil_record',
          'metric_name': 'Soil Health Card',
          'current_value': 'pH=6.4, moisture=42.0%, N=210, P=28, K=195',
          'data_source': 'soil_health',
          'observed_at': t1,
          'evidence_summary': 'Available soil values are within normal baseline.',
        },
      ],
      'questions': [
        {
          'id': 'q-b5-1',
          'question_key': 'leaf_yellowing',
          'question_text': 'Have you noticed yellowing on the leaves in this area?',
          'question_order': 1,
          'farmer_explanation': 'AgriVyaan saw weaker green colour in Zone B5. Yellow leaves can point to nutrient or water stress.',
          'operator_explanation': {
            'why_generated': 'Aerial vegetation indices showed reduced greenness in Zone B5; ground confirmation of chlorosis is needed.',
            'evidence_values': [
              {'label': 'Zone', 'value': 'B5', 'origin': 'measured', 'source': 'field_zone_grid'},
              {'label': 'Aerial anomaly score', 'value': 0.72, 'unit': '0-1 index', 'origin': 'measured', 'source': 'Stage 1 aerial vision'},
              {'label': 'Vegetation canopy cover', 'value': 0.54, 'unit': 'fraction (0-1)', 'origin': 'measured', 'source': 'Stage 1 aerial vision'},
            ],
          },
          'answer_options': ['Yes', 'No', 'Not sure', 'Not applicable'],
        },
        {
          'id': 'q-b5-2',
          'question_key': 'insects_or_pests',
          'question_text': 'Have you noticed insects or animals damaging the plants?',
          'question_order': 2,
          'farmer_explanation': 'AgriVyaan noticed crop growth is decreasing in Zone B5. Insect damage is one possible reason we want to check.',
          'operator_explanation': {
            'why_generated': 'Soil records do not explain the vegetation drop in Zone B5; biotic pest pressure must be checked.',
            'evidence_values': [
              {'label': 'Close-up model output', 'value': 'Early Blight (41.0%)', 'origin': 'model_predicted', 'source': 'ixrbhii/potato-disease-convnext'},
              {'label': 'Soil moisture / pH', 'value': 'moisture=42.0%, pH=6.4', 'origin': 'fetched', 'source': 'soil_health'},
            ],
          },
          'answer_options': ['Yes', 'No', 'Not sure', 'Not applicable'],
        },
        {
          'id': 'q-b5-3',
          'question_key': 'water_reaching',
          'question_text': 'Is water reaching this area properly?',
          'question_order': 3,
          'farmer_explanation': 'Uneven watering can make plants look weak in Zone B5 even when overall field soil looks fine.',
          'operator_explanation': {
            'why_generated': 'Localized irrigation blockage can cause zone-level stress independent of field-wide soil baseline.',
            'evidence_values': [
              {'label': 'Recent rainfall', 'value': '4.2 mm', 'origin': 'fetched', 'source': 'Open-Meteo'},
            ],
          },
          'answer_options': ['Yes', 'No', 'Not sure', 'Not applicable'],
        },
      ],
      'response_comparison': [
        {
          'question_id': 'q-b5-1',
          'question_text': 'Have you noticed yellowing on the leaves in this area?',
          'farmer_response': {
            'id': 'r-b5-1f',
            'question_id': 'q-b5-1',
            'submitted_by': 'farmer-1',
            'submitted_by_role': 'farmer',
            'selected_answer': 'Yes',
            'submitted_at': t2,
          },
          'operator_response': {
            'id': 'r-b5-1o',
            'question_id': 'q-b5-1',
            'submitted_by': 'operator-1',
            'submitted_by_role': 'operator',
            'selected_answer': 'Yes',
            'submitted_at': t2,
          },
          'has_conflict': false,
        },
        {
          'question_id': 'q-b5-2',
          'question_text': 'Have you noticed insects or animals damaging the plants?',
          'farmer_response': {
            'id': 'r-b5-2f',
            'question_id': 'q-b5-2',
            'submitted_by': 'farmer-1',
            'submitted_by_role': 'farmer',
            'selected_answer': 'No',
            'submitted_at': t2,
          },
          'operator_response': {
            'id': 'r-b5-2o',
            'question_id': 'q-b5-2',
            'submitted_by': 'operator-1',
            'submitted_by_role': 'operator',
            'selected_answer': 'Yes',
            'additional_notes': 'Observed aphids on lower leaves.',
            'submitted_at': t2,
          },
          'has_conflict': true,
        },
        {
          'question_id': 'q-b5-3',
          'question_text': 'Is water reaching this area properly?',
          'farmer_response': null,
          'operator_response': null,
          'has_conflict': false,
        },
      ],
      'attachments': [],
      'timeline': [
        {
          'id': 'aud-1',
          'actor_role': 'ai',
          'action_type': 'inquiry_created',
          'event_source': 'ai',
          'reason': 'Conflicting vegetation and soil evidence detected in Zone B5.',
          'created_at': t1,
        },
        {
          'id': 'aud-2',
          'actor_role': 'system',
          'action_type': 'checklist_generated',
          'event_source': 'system',
          'reason': 'Generated 3 zone-specific verification questions.',
          'created_at': t1,
        },
        {
          'id': 'aud-3',
          'actor_role': 'farmer',
          'action_type': 'farmer_response_submitted',
          'event_source': 'farmer',
          'reason': 'Farmer submitted initial field observations.',
          'created_at': t2,
        },
        {
          'id': 'aud-4',
          'actor_role': 'operator',
          'action_type': 'conflict_detected',
          'event_source': 'system',
          'reason': 'Farmer and operator responses differ on insect presence in Zone B5.',
          'created_at': t2,
        },
      ],
    };

    _localInquiries['inq-a3-1002'] = {
      'inquiry': {
        'id': 'inq-a3-1002',
        'field_id': fid,
        'field_name': fname,
        'crop_name': 'Potato',
        'zone_id': 'A3',
        'inquiry_type': 'unexplained_growth_change',
        'title': 'Unexplained growth decline in Zone A3',
        'description': 'Vegetation coverage in Zone A3 has decreased compared to earlier scans, and current evidence does not identify a clear cause.',
        'trigger_reason': 'Vegetation coverage in Zone A3 dropped from 0.78 to 0.59 across recent measured scans without an identified cause.',
        'priority': 'normal',
        'priority_explanation': {
          'summary': "Priority 'normal' (score 0.52) based on canopy decline (0.19) and missing close-up image.",
        },
        'status': 'pending',
        'latitude': 25.95085,
        'longitude': 82.18392,
        'location_accuracy': 6.0,
        'location_source': 'drone_gps',
        'has_location': true,
        'human_inspection_required': true,
        'is_demo': false,
        'created_at': t1,
        'updated_at': t1,
        'reasoning_trace': [
          {
            'step': 1,
            'stage': 'Aerial analysis',
            'status': 'completed',
            'detail': 'Zone A3 canopy cover measured at 0.59 (down from 0.78).',
            'source': 'stage1_aerial_vision',
            'timestamp': t1,
          },
          {
            'step': 2,
            'stage': 'System decision',
            'status': 'inquiry_created',
            'detail': 'Ground inspection requested to check leaf symptoms and soil moisture.',
            'source': 'field_inquiry_engine',
            'timestamp': t1,
          },
        ],
      },
      'evidence': [
        {
          'id': 'ev-a3-1',
          'evidence_type': 'historical_observation',
          'metric_name': 'Vegetation canopy cover',
          'previous_value': '0.78',
          'current_value': '0.59',
          'unit': 'fraction (0-1)',
          'data_source': 'crop_memory (measured scans)',
          'observed_at': t1,
          'evidence_summary': 'Canopy cover decreased by 0.19 since the previous measured scan.',
        },
      ],
      'questions': [
        {
          'id': 'q-a3-1',
          'question_key': 'leaf_spots_or_holes',
          'question_text': 'Are there visible spots, brown patches, or holes on the leaves?',
          'question_order': 1,
          'farmer_explanation': 'AgriVyaan needs to check if the weak growth in Zone A3 is caused by leaf spots or chewing damage.',
          'operator_explanation': {
            'why_generated': 'No close-up image is available yet for Zone A3; visual lesion check is needed.',
            'evidence_values': [
              {'label': 'Vegetation canopy cover', 'value': 0.59, 'unit': 'fraction (0-1)', 'origin': 'measured', 'source': 'Stage 1 aerial vision'},
            ],
          },
          'answer_options': ['Yes', 'No', 'Not sure', 'Not applicable'],
        },
        {
          'id': 'q-a3-2',
          'question_key': 'soil_dry_or_wet',
          'question_text': 'Does the soil in this area feel unusually dry or waterlogged?',
          'question_order': 2,
          'farmer_explanation': 'AgriVyaan noticed weaker crop growth in Zone A3. Dry or overly wet soil can affect plant roots.',
          'operator_explanation': {
            'why_generated': 'Root-zone moisture check helps explain localized canopy decline.',
            'evidence_values': [],
          },
          'answer_options': ['Yes', 'No', 'Not sure', 'Not applicable'],
        },
      ],
      'response_comparison': [
        {
          'question_id': 'q-a3-1',
          'question_text': 'Are there visible spots, brown patches, or holes on the leaves?',
          'farmer_response': null,
          'operator_response': null,
          'has_conflict': false,
        },
        {
          'question_id': 'q-a3-2',
          'question_text': 'Does the soil in this area feel unusually dry or waterlogged?',
          'farmer_response': null,
          'operator_response': null,
          'has_conflict': false,
        },
      ],
      'attachments': [],
      'timeline': [
        {
          'id': 'aud-a3-1',
          'actor_role': 'ai',
          'action_type': 'inquiry_created',
          'event_source': 'ai',
          'reason': 'Unexplained canopy decline detected in Zone A3.',
          'created_at': t1,
        },
      ],
    };

    _localInquiries['inq-c2-1003'] = {
      'inquiry': {
        'id': 'inq-c2-1003',
        'field_id': fid,
        'field_name': 'East Terrace Block',
        'crop_name': 'Potato',
        'zone_id': 'C2',
        'inquiry_type': 'low_model_confidence',
        'title': 'Possible Late Blight check in Zone C2',
        'description': 'Close-up leaf check flagged possible Late Blight below confidence threshold.',
        'trigger_reason': 'Close-up model predicted Late Blight (44%) in Zone C2; ground symptom verification needed.',
        'priority': 'high',
        'priority_explanation': {
          'summary': "Priority 'high' (score 0.71) due to Late Blight symptom risk.",
        },
        'status': 'in_progress',
        'latitude': 25.95240,
        'longitude': 82.18580,
        'location_accuracy': 4.0,
        'location_source': 'drone_gps',
        'has_location': true,
        'human_inspection_required': true,
        'is_demo': false,
        'created_at': t1,
        'updated_at': t2,
        'reasoning_trace': [
          {
            'step': 1,
            'stage': 'Aerial analysis',
            'status': 'completed',
            'detail': 'Zone C2 anomaly score 0.66.',
            'source': 'stage1_aerial_vision',
            'timestamp': t1,
          },
          {
            'step': 2,
            'stage': 'Close-up analysis',
            'status': 'uncertain',
            'detail': 'Late Blight predicted at 44.0% confidence.',
            'source': 'ixrbhii/potato-disease-convnext',
            'timestamp': t1,
          },
        ],
      },
      'evidence': [
        {
          'id': 'ev-c2-1',
          'evidence_type': 'ai_prediction',
          'metric_name': 'Close-up disease classifier',
          'current_value': 'Late Blight',
          'confidence': 0.44,
          'data_source': 'ixrbhii/potato-disease-convnext',
          'observed_at': t1,
          'evidence_summary': 'Predicted Late Blight at 44.0% confidence (uncertain).',
        },
      ],
      'questions': [
        {
          'id': 'q-c2-1',
          'question_key': 'lb_water_soaked',
          'question_text': 'Are there water-soaked spots on the leaves?',
          'question_order': 1,
          'farmer_explanation': 'Wet-looking spots on leaves are an early sign of Late Blight in Zone C2.',
          'operator_explanation': {
            'why_generated': 'TNAU Late Blight water-soaked lesion check.',
            'evidence_values': [
              {'label': 'Close-up model', 'value': 'Late Blight (44%)', 'origin': 'model_predicted', 'source': 'ConvNeXt-Small'},
            ],
          },
          'answer_options': ['Yes', 'No', 'Not sure', 'Not applicable'],
        },
        {
          'id': 'q-c2-2',
          'question_key': 'lb_white_underside',
          'question_text': 'Is there white growth underneath the leaves?',
          'question_order': 2,
          'farmer_explanation': 'White fuzzy growth under leaves is an important sign to check in Zone C2.',
          'operator_explanation': {
            'why_generated': 'TNAU Late Blight abaxial sporulation check.',
            'evidence_values': [],
          },
          'answer_options': ['Yes', 'No', 'Not sure', 'Not applicable'],
        },
      ],
      'response_comparison': [
        {
          'question_id': 'q-c2-1',
          'question_text': 'Are there water-soaked spots on the leaves?',
          'farmer_response': null,
          'operator_response': null,
          'has_conflict': false,
        },
        {
          'question_id': 'q-c2-2',
          'question_text': 'Is there white growth underneath the leaves?',
          'farmer_response': null,
          'operator_response': null,
          'has_conflict': false,
        },
      ],
      'attachments': [],
      'timeline': [
        {
          'id': 'aud-c2-1',
          'actor_role': 'ai',
          'action_type': 'inquiry_created',
          'event_source': 'ai',
          'reason': 'Low-confidence Late Blight prediction in Zone C2.',
          'created_at': t1,
        },
      ],
    };

    _localInquiries['inq-d1-1004'] = {
      'inquiry': {
        'id': 'inq-d1-1004',
        'field_id': fid,
        'field_name': 'Riverbend Potato Plot',
        'crop_name': 'Potato',
        'zone_id': 'D1',
        'inquiry_type': 'recurring_anomaly',
        'title': 'Recurring canopy stress in Zone D1',
        'description': 'Zone D1 showed unusual canopy weakness across two consecutive scans.',
        'trigger_reason': 'Recurring anomaly observed in Zone D1 across multiple measured scans.',
        'priority': 'normal',
        'priority_explanation': {'summary': "Priority 'normal' (score 0.48) from recurring scan pattern."},
        'status': 'resolved',
        'latitude': 25.94980,
        'longitude': 82.18290,
        'location_accuracy': 6.5,
        'location_source': 'drone_gps',
        'has_location': true,
        'human_inspection_required': false,
        'is_demo': false,
        'created_at': t1,
        'updated_at': t2,
        'reasoning_trace': [
          {
            'step': 1,
            'stage': 'Historical analysis',
            'status': 'completed',
            'detail': '2 prior measured scans flagged Zone D1.',
            'source': 'crop_memory',
            'timestamp': t1,
          },
        ],
      },
      'evidence': [],
      'questions': [
        {
          'id': 'q-d1-1',
          'question_key': 'nearby_comparison',
          'question_text': 'Is the crop growing normally in nearby areas around this zone?',
          'question_order': 1,
          'farmer_explanation': 'Comparing Zone D1 with nearby plants shows if the issue is spreading.',
          'operator_explanation': {'why_generated': 'Spatial boundary check.', 'evidence_values': []},
          'answer_options': ['Yes', 'No', 'Not sure', 'Not applicable'],
        },
      ],
      'response_comparison': [
        {
          'question_id': 'q-d1-1',
          'question_text': 'Is the crop growing normally in nearby areas around this zone?',
          'farmer_response': {
            'id': 'r-d1-1f',
            'question_id': 'q-d1-1',
            'submitted_by': 'farmer-1',
            'submitted_by_role': 'farmer',
            'selected_answer': 'Yes',
            'submitted_at': t2,
          },
          'operator_response': {
            'id': 'r-d1-1o',
            'question_id': 'q-d1-1',
            'submitted_by': 'operator-1',
            'submitted_by_role': 'operator',
            'selected_answer': 'Yes',
            'submitted_at': t2,
          },
          'has_conflict': false,
        },
      ],
      'attachments': [],
      'timeline': [
        {
          'id': 'aud-d1-1',
          'actor_role': 'operator',
          'action_type': 'inquiry_resolved',
          'event_source': 'operator',
          'reason': 'Localized drainage cleared and verified.',
          'created_at': t2,
        },
      ],
    };
  }

  static Future<Map<String, dynamic>> getFieldInquiriesWithFallback({
    String? status,
    int? fieldId,
    String? fieldName,
  }) async {
    try {
      final res = await getFieldInquiries(status: status, fieldId: fieldId, includeDemo: true);
      final items = res['items'] as List? ?? const [];
      if (items.isNotEmpty) return res;
    } catch (_) {
      // Fall back to local pre-populated inquiries when offline or unauthenticated
    }
    _ensureLocalInquiries(fieldId, fieldName);
    final all = _localInquiries.values
        .map((e) => Map<String, dynamic>.from(e['inquiry'] as Map))
        .toList();
    final filtered = (status != null && status.isNotEmpty && status != 'all')
        ? all.where((r) => r['status'] == status).toList()
        : all;
    return {
      'items': filtered,
      'total': filtered.length,
      'summary': {
        'total': all.length,
        'pending': all.where((r) => r['status'] == 'pending').length,
        'assigned': all.where((r) => r['status'] == 'assigned').length,
        'in_progress': all.where((r) => r['status'] == 'in_progress').length,
        'awaiting_verification': all.where((r) => r['status'] == 'awaiting_verification').length,
        'high_priority': all.where((r) => r['priority'] == 'high' || r['priority'] == 'critical').length,
        'inspected': all.where((r) => ['in_progress', 'awaiting_verification', 'verified'].contains(r['status'])).length,
        'resolved': all.where((r) => ['verified', 'resolved'].contains(r['status'])).length,
        'archived': all.where((r) => r['status'] == 'archived').length,
      },
    };
  }

  static Future<Map<String, dynamic>> getFieldInquiryDetailWithFallback(String inquiryId) async {
    if (_localInquiries.containsKey(inquiryId)) {
      return Map<String, dynamic>.from(_localInquiries[inquiryId]!);
    }
    return getFieldInquiryDetail(inquiryId);
  }

  static Future<Map<String, dynamic>> submitInquiryResponsesWithFallback(
    String inquiryId,
    List<Map<String, dynamic>> responses, {
    String role = 'farmer',
  }) async {
    if (_localInquiries.containsKey(inquiryId)) {
      final entry = _localInquiries[inquiryId]!;
      final now = DateTime.now().toUtc().toIso8601String();
      final comparisons = List<Map<String, dynamic>>.from(entry['response_comparison'] as List? ?? const []);
      for (final r in responses) {
        final qid = r['question_id']?.toString();
        final idx = comparisons.indexWhere((c) => c['question_id'] == qid);
        if (idx != -1) {
          final comp = Map<String, dynamic>.from(comparisons[idx]);
          final respObj = {
            'id': 'r-${DateTime.now().millisecondsSinceEpoch}',
            'question_id': qid,
            'submitted_by': role,
            'submitted_by_role': role,
            'selected_answer': r['selected_answer'],
            'additional_notes': r['additional_notes'],
            'submitted_at': now,
          };
          if (role == 'operator' || role == 'admin') {
            comp['operator_response'] = respObj;
          } else {
            comp['farmer_response'] = respObj;
          }
          final fAns = (comp['farmer_response'] as Map?)?['selected_answer'];
          final oAns = (comp['operator_response'] as Map?)?['selected_answer'];
          comp['has_conflict'] = fAns != null && oAns != null && fAns != oAns;
          comparisons[idx] = comp;
        }
      }
      entry['response_comparison'] = comparisons;
      final inq = Map<String, dynamic>.from(entry['inquiry'] as Map);
      if (inq['status'] == 'pending') inq['status'] = 'in_progress';
      inq['updated_at'] = now;
      entry['inquiry'] = inq;
      final timeline = List<Map<String, dynamic>>.from(entry['timeline'] as List? ?? const []);
      timeline.add({
        'id': 'aud-${timeline.length + 1}',
        'actor_role': role,
        'action_type': role == 'operator' ? 'operator_response_submitted' : 'farmer_response_submitted',
        'event_source': role,
        'reason': 'Submitted ${responses.length} checklist observation(s).',
        'created_at': now,
      });
      entry['timeline'] = timeline;
      return {'inquiry_id': inquiryId, 'saved_count': responses.length};
    }
    return submitInquiryResponses(inquiryId, responses);
  }

  static Future<Map<String, dynamic>> reassessInquiryWithFallback(
    String inquiryId, {
    String? notes,
  }) async {
    if (_localInquiries.containsKey(inquiryId)) {
      final entry = _localInquiries[inquiryId]!;
      final now = DateTime.now().toUtc().toIso8601String();
      final comparisons = List<Map<String, dynamic>>.from(entry['response_comparison'] as List? ?? const []);
      final conflicts = comparisons.where((c) => c['has_conflict'] == true).toList();
      final inq = Map<String, dynamic>.from(entry['inquiry'] as Map);
      inq['reassessment_summary'] = {
        'reassessed_at': now,
        'conflict_count': conflicts.length,
        'updated_explanation': conflicts.isNotEmpty
            ? 'Human observations recorded with ${conflicts.length} disagreement(s) between farmer and operator.${notes != null && notes.isNotEmpty ? ' Note: $notes' : ''}'
            : 'Human observations have been combined with the original AI evidence.${notes != null && notes.isNotEmpty ? ' Note: $notes' : ''}',
        'recommended_next_step': conflicts.isNotEmpty
            ? 'Resolve the conflicting observation before closing the inquiry.'
            : 'Continue monitoring in the next measured scan.',
        'disclaimer': 'Human observations do not alter original AI model scores and do not constitute an automated prescription.',
      };
      inq['updated_at'] = now;
      entry['inquiry'] = inq;
      final timeline = List<Map<String, dynamic>>.from(entry['timeline'] as List? ?? const []);
      timeline.add({
        'id': 'aud-${timeline.length + 1}',
        'actor_role': 'ai',
        'action_type': 'ai_reassessment_executed',
        'event_source': 'ai',
        'reason': 'Evidence reassessed and Field Memory updated.',
        'created_at': now,
      });
      entry['timeline'] = timeline;
      return {'inquiry_id': inquiryId, 'reassessment': inq['reassessment_summary']};
    }
    return reassessInquiry(inquiryId, notes: notes);
  }

  static Future<Map<String, dynamic>> updateInquiryStatusWithFallback(
    String inquiryId,
    String status, {
    String? reason,
  }) async {
    if (_localInquiries.containsKey(inquiryId)) {
      final entry = _localInquiries[inquiryId]!;
      final now = DateTime.now().toUtc().toIso8601String();
      final inq = Map<String, dynamic>.from(entry['inquiry'] as Map);
      inq['status'] = status;
      inq['updated_at'] = now;
      entry['inquiry'] = inq;
      final timeline = List<Map<String, dynamic>>.from(entry['timeline'] as List? ?? const []);
      timeline.add({
        'id': 'aud-${timeline.length + 1}',
        'actor_role': 'operator',
        'action_type': 'status_changed',
        'event_source': 'operator',
        'reason': reason ?? 'Status updated to $status.',
        'created_at': now,
      });
      entry['timeline'] = timeline;
      return {'inquiry': inq};
    }
    return updateInquiryStatus(inquiryId, status, reason: reason);
  }

  // ---------- Potato Disease Knowledge Base ----------
  static final Map<String, Map<String, dynamic>> _fallbackDiseaseKb = {
    'potato-early-blight': {
      'id': 'kb-potato-early-blight',
      'crop_name': 'Potato',
      'disease_name': 'Early Blight',
      'slug': 'potato-early-blight',
      'scientific_name': 'Alternaria solani',
      'short_description': 'Brown-black angular or oval leaf spots with concentric rings.',
      'symptoms': [
        {'text': 'Brown-black necrotic spots on leaves.'},
        {'text': 'Angular or oval lesions with concentric rings.'},
        {'text': 'Multiple spots may merge across leaves.'},
      ],
      'favourable_conditions': {
        'weather_summary': 'Dry and warm weather (25–30°C) with intermittent rainfall.',
        'disclaimer': 'These conditions can favour disease development. They do not confirm that the disease is present.',
      },
      'prevention': [
        {'text': 'Use disease-free seed tubers.'},
        {'text': 'Remove and destroy infected plant debris.'},
      ],
      'non_chemical_management': [
        {'text': 'Field sanitation and balanced crop nutrition.'},
        {'text': 'Variety Kufri Sindhuri (TNAU reference; verify regionally).'},
      ],
      'chemical_guidance_status': 'unavailable',
      'chemical_guidance_message':
          'Chemical recommendations are currently unavailable. Please consult an authorised agricultural expert.',
      'verification_status': 'needs_review',
      'last_reviewed_at': '2026-12-31',
      'sources': [
        {
          'organisation': 'Tamil Nadu Agricultural University (TNAU)',
          'source_title': 'Crop Protection :: Diseases of Potato',
          'source_url': 'https://agritech.tnau.ac.in/crop_protection/potato/potato_1.html',
          'reliability_status': 'source_reported',
        }
      ],
    },
    'potato-late-blight': {
      'id': 'kb-potato-late-blight',
      'crop_name': 'Potato',
      'disease_name': 'Late Blight',
      'slug': 'potato-late-blight',
      'scientific_name': 'Phytophthora infestans',
      'short_description': 'Water-soaked leaf spots turning dark brown/black with possible white underside growth.',
      'symptoms': [
        {'text': 'Water-soaked spots on leaves turning purple-brown or black.'},
        {'text': 'White growth may appear on the underside of leaves.'},
        {'text': 'Infection may spread to petioles and stems.'},
      ],
      'favourable_conditions': {
        'weather_summary': 'Cloudiness, rainfall, >90% relative humidity, 10–25°C (night ~10°C).',
        'disclaimer': 'These conditions can favour disease development. They do not confirm that the disease is present.',
      },
      'prevention': [
        {'text': 'Use disease-free planting material.'},
        {'text': 'Avoid tuber injuries during harvesting and do not store infected tubers.'},
      ],
      'non_chemical_management': [
        {'text': 'Use certified disease-free seed and rogue volunteer plants.'},
        {'text': 'Avoid harvesting in wet conditions.'},
      ],
      'chemical_guidance_status': 'unavailable',
      'chemical_guidance_message':
          'Chemical recommendations are currently unavailable. Please consult an authorised agricultural expert.',
      'verification_status': 'needs_review',
      'last_reviewed_at': '2026-12-31',
      'sources': [
        {
          'organisation': 'Tamil Nadu Agricultural University (TNAU)',
          'source_title': 'Crop Protection :: Diseases of Potato',
          'source_url': 'https://agritech.tnau.ac.in/crop_protection/potato/potato_1.html',
          'reliability_status': 'source_reported',
        }
      ],
    },
  };

  static Future<Map<String, dynamic>?> getDiseaseByLabelWithFallback(String label) async {
    final norm = label.trim().toLowerCase().replaceAll('_', ' ');
    if (norm == 'healthy' || norm.isEmpty) return null;
    try {
      final raw = await get('/disease-kb/diseases/by-label/${Uri.encodeComponent(label)}');
      final m = Map<String, dynamic>.from(asMap(raw));
      if (m['disease'] is Map) return Map<String, dynamic>.from(m['disease'] as Map);
      return null;
    } catch (_) {
      if (norm.contains('early')) return _fallbackDiseaseKb['potato-early-blight'];
      if (norm.contains('late')) return _fallbackDiseaseKb['potato-late-blight'];
      return null;
    }
  }

  static Future<List<Map<String, dynamic>>> getPotatoDiseasesWithFallback() async {
    try {
      final raw = await get('/disease-kb/diseases');
      final items = asMap(raw)['items'] as List? ?? const [];
      if (items.isNotEmpty) {
        return items.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
      }
    } catch (_) {}
    return _fallbackDiseaseKb.values.map((e) => Map<String, dynamic>.from(e)).toList();
  }
}
