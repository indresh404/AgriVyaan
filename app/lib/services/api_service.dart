import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

/// Backend API client for AgriVyaan.
/// App should call the backend only (no direct Supabase).
class ApiService {
  static Future<void> warmUp() async {
    try {
      final root = baseUrl.replaceFirst(RegExp(r'/v1/?$'), '');
      await http.get(Uri.parse('$root/health')).timeout(const Duration(seconds: 4));
    } catch (_) {}
  }

  static const _accessKey = 'av_access_token';
  static const _refreshKey = 'av_refresh_token';

  static String get baseUrl {
    final v = dotenv.env['BACKEND_URL']?.trim();
    if (v != null && v.isNotEmpty) return v.replaceAll(RegExp(r'/$'), '');
    return 'http://10.0.2.2:8000/v1'; // Android emulator default
  }

  static Future<String?> getAccessToken() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_accessKey);
  }

  static Future<void> setTokens(String access, String refresh) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_accessKey, access);
    await prefs.setString(_refreshKey, refresh);
  }

  static Future<void> clearTokens() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_accessKey);
    await prefs.remove(_refreshKey);
  }

  static Future<Map<String, String>> _headers({bool json = true}) async {
    final token = await getAccessToken();
    final h = <String, String>{};
    if (json) h['Content-Type'] = 'application/json';
    if (token != null && token.isNotEmpty) h['Authorization'] = 'Bearer $token';
    return h;
  }

  static dynamic _decode(http.Response res) {
    final body = res.body.isEmpty ? {} : jsonDecode(res.body);
    if (res.statusCode >= 200 && res.statusCode < 300) return body;
    String msg = 'Request failed (${res.statusCode})';
    if (body is Map && body['error'] is Map) {
      msg = (body['error']['message'] ?? msg).toString();
    } else if (body is Map && body['detail'] is Map && body['detail']['error'] is Map) {
      msg = (body['detail']['error']['message'] ?? msg).toString();
    } else if (body is Map && body['detail'] is String) {
      msg = body['detail'].toString();
    } else if (body is Map && body['detail'] is List && (body['detail'] as List).isNotEmpty) {
      final first = (body['detail'] as List).first;
      if (first is Map) {
        final loc = (first['loc'] is List) ? (first['loc'] as List).join('.') : '';
        final m = (first['msg'] ?? '').toString();
        msg = loc.isNotEmpty ? '$loc: $m' : m;
      } else {
        msg = first.toString();
      }
    }
    throw Exception(msg);
  }

  static const Duration _timeout = Duration(seconds: 12);

  static Future<dynamic> get(String path) async {
    final res = await http.get(Uri.parse('$baseUrl$path'), headers: await _headers()).timeout(_timeout);
    return _decode(res);
  }

  static Future<dynamic> post(String path, Map<String, dynamic> body) async {
    final res = await http.post(Uri.parse('$baseUrl$path'),
        headers: await _headers(), body: jsonEncode(body)).timeout(_timeout);
    return _decode(res);
  }

  static Future<dynamic> patch(String path, Map<String, dynamic> body) async {
    final res = await http.patch(Uri.parse('$baseUrl$path'),
        headers: await _headers(), body: jsonEncode(body)).timeout(_timeout);
    return _decode(res);
  }

  static Future<dynamic> delete(String path) async {
    final res = await http.delete(Uri.parse('$baseUrl$path'), headers: await _headers()).timeout(_timeout);
    return _decode(res);
  }

  // ---------- Auth ----------
  static Future<Map<String, dynamic>> login({required String phone, required String pin}) async {
    final data = await post('/auth/login', {'phone': phone, 'pin': pin});
    final map = Map<String, dynamic>.from(data as Map);
    await setTokens(map['access_token']?.toString() ?? '', map['refresh_token']?.toString() ?? '');
    return map;
  }

  static Future<Map<String, dynamic>> register(Map<String, dynamic> payload) async {
    final data = await post('/auth/register', payload);
    final map = Map<String, dynamic>.from(data as Map);
    if (map['access_token'] != null) {
      await setTokens(map['access_token'].toString(), map['refresh_token']?.toString() ?? '');
    }
    return map;
  }

  static Future<Map<String, dynamic>> me() async {
    final data = await get('/me');
    return Map<String, dynamic>.from(data as Map);
  }

  // ---------- Soil OCR (backend) ----------
  static Future<Map<String, dynamic>> uploadSoilOcr({
    required int fieldid,
    required File file,
  }) async {
    final token = await getAccessToken();
    final uri = Uri.parse('$baseUrl/soil/ocr?fieldid=$fieldid');
    final req = http.MultipartRequest('POST', uri);
    if (token != null && token.isNotEmpty) {
      req.headers['Authorization'] = 'Bearer $token';
    }
    req.files.add(await http.MultipartFile.fromPath('file', file.path));
    final streamed = await req.send();
    final res = await http.Response.fromStream(streamed);
    final data = _decode(res);
    return Map<String, dynamic>.from(data as Map);
  }

  static Future<Map<String, dynamic>> confirmSoil(String soilId) async {
    final data = await post('/soil/$soilId/confirm', {'is_verified': true});
    return Map<String, dynamic>.from(data as Map);
  }

  static Future<Map<String, dynamic>> updateSoil(String soilId, Map<String, dynamic> payload) async {
    final data = await patch('/soil/$soilId', payload);
    return Map<String, dynamic>.from(data as Map);
  }

  // ---------- Fields / Requests ----------
  static Future<dynamic> getFields() => get('/fields');
  static Future<dynamic> createField(Map<String, dynamic> payload) => post('/fields', payload);
  static Future<dynamic> createRequest(Map<String, dynamic> payload) => post('/requests', payload);
  static Future<dynamic> getRequests() => get('/requests');
}
