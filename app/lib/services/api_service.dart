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
    final data = await post(
      '/agent/message',
      body,
      timeout: const Duration(seconds: 8),
    );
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
      post('/requests', payload, timeout: const Duration(seconds: 15));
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
}
