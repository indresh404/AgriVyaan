import 'package:flutter/foundation.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';

/// Single source of truth for the Flutter app's backend environment.
///
/// Configured in `app/.env`:
///   APP_ENV=development
///   BACKEND_URL=http://<laptop-lan-ip>:8000/v1
///   PRODUCTION_BACKEND_URL=https://<service>.onrender.com/v1
///   USE_PRODUCTION_BACKEND=false
///   API_TIMEOUT_SECONDS=30
///
/// No device IP is hardcoded in Dart source.
class AppConfig {
  AppConfig._();

  static const String _defaultTimeoutSeconds = '30';

  static String _env(String key, {String fallback = ''}) {
    if (!dotenv.isInitialized) return fallback;
    final v = dotenv.env[key]?.trim();
    return (v == null || v.isEmpty) ? fallback : v;
  }

  static String get appEnv => _env('APP_ENV', fallback: 'development');

  static String get google3dTilesKey => _env(
        'NEXT_PUBLIC_GOOGLE_3D_TILES_KEY',
        fallback: 'AIzaSyAehlK4zvlpA8mkWPyplFuIOvbOOVECkus',
      );

  static bool get isProductionEnv => appEnv.toLowerCase() == 'production';

  static bool get useProductionBackend {
    final v = _env('USE_PRODUCTION_BACKEND', fallback: 'false').toLowerCase();
    return v == 'true' || v == '1' || v == 'yes';
  }

  static String get _rawBackendUrl {
    if (useProductionBackend) {
      final prod = _env('PRODUCTION_BACKEND_URL');
      if (prod.isNotEmpty) return prod;
    }
    return _env('BACKEND_URL');
  }

  static String? _validatedUrl(String raw) {
    final value = raw.trim().replaceFirst(RegExp(r'/+$'), '');
    if (value.isEmpty) return null;
    final uri = Uri.tryParse(value);
    if (uri == null || !(uri.scheme == 'http' || uri.scheme == 'https') || uri.host.isEmpty) {
      return null;
    }
    return value;
  }

  /// Base URL including `/v1`, e.g. `http://192.168.1.35:8000/v1`.
  /// Empty string when configuration is missing or invalid.
  static String get backendUrl => _validatedUrl(_rawBackendUrl) ?? '';

  static bool get hasValidBackendUrl => backendUrl.isNotEmpty;

  /// Backend root without `/v1`, used for `/health`.
  static String get backendRootUrl => backendUrl.replaceFirst(RegExp(r'/v1/?$'), '');

  static int get timeoutSeconds {
    final raw = _env('API_TIMEOUT_SECONDS', fallback: _defaultTimeoutSeconds);
    final parsed = int.tryParse(raw);
    if (parsed == null) return 30;
    return parsed.clamp(5, 180);
  }

  static Duration get timeout => Duration(seconds: timeoutSeconds);

  /// Safe startup diagnostics (never includes tokens or secrets).
  static String get startupDiagnostic {
    final url = hasValidBackendUrl ? backendUrl : '<invalid or missing BACKEND_URL>';
    return 'env=$appEnv, backend=$url, timeout=${timeoutSeconds}s';
  }

  static String get configError {
    if (hasValidBackendUrl) return '';
    final key = useProductionBackend && _env('PRODUCTION_BACKEND_URL').isEmpty
        ? 'PRODUCTION_BACKEND_URL'
        : 'BACKEND_URL';
    return 'Backend URL is not configured correctly in app/.env ($key must be an http/https URL ending in /v1).';
  }

  static void logStartupDiagnostic() {
    debugPrint('[AgriVyaan config] $startupDiagnostic');
    if (!hasValidBackendUrl) {
      debugPrint('[AgriVyaan config] ${configError}');
    }
  }
}
