import 'package:flutter/foundation.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

class SupabaseService {
  static SupabaseClient get client => Supabase.instance.client;

  static Future<void> initialize() async {
    final url = dotenv.env['SUPABASE_URL']?.trim();
    final anonKey = dotenv.env['SUPABASE_ANON_KEY']?.trim();

    if (url == null ||
        url.isEmpty ||
        anonKey == null ||
        anonKey.isEmpty ||
        url.contains('YOUR_PROJECT') ||
        anonKey.contains('YOUR_SUPABASE')) {
      throw StateError(
        'Set SUPABASE_URL and SUPABASE_ANON_KEY in app/.env before using cloud features.',
      );
    }

    await Supabase.initialize(url: url, anonKey: anonKey);
    debugPrint('Supabase initialized successfully.');
  }
}