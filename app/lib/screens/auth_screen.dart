import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:geolocator/geolocator.dart';
import 'package:http/http.dart' as http;
import '../services/app_state.dart';
import '../utils/app_theme.dart';

class AuthScreen extends StatefulWidget {
  const AuthScreen({super.key});
  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  final _phone = TextEditingController();
  final _name = TextEditingController();
  final _location = TextEditingController();
  final _otp = TextEditingController();

  bool _isLogin = true;
  bool _loading = false;
  bool _showOtpBanner = false;
  bool _gettingLocation = false;
  String? _error;
  Timer? _bannerTimer;

  // steps
  int _step = 0; // register: 0 name,1 location,2 phone,3 otp | login: 0 phone,1 otp
  String _currentOtp = '';
  static const String _backendPin = '123456';
  String _generateOtp() { final r = Random(); return (100000 + r.nextInt(900000)).toString(); }

  @override
  void dispose() {
    _bannerTimer?.cancel();
    _phone.dispose(); _name.dispose(); _location.dispose(); _otp.dispose();
    super.dispose();
  }

  int get _totalSteps => _isLogin ? 2 : 4;
  String get _stepTitle {
    if (_isLogin) return _step == 0 ? 'Enter your phone number' : 'Verify code';
    const t = ['What is your name?', 'Your location', 'Phone number', 'Verify code'];
    return t[_step.clamp(0, 3)];
  }
  String get _stepSub {
    if (_isLogin) return _step == 0 ? 'We will send a code to continue.' : 'Enter the code shown above.';
    const t = [
      'Just your name. Farm details can be added later.',
      'We can detect your location automatically.',
      'Use your mobile number to continue.',
      'Enter the code shown above.'
    ];
    return t[_step.clamp(0, 3)];
  }

  void _resetFlow({bool? login}) {
    setState(() {
      if (login != null) _isLogin = login;
      _step = 0; _error = null; _otp.clear(); _loading = false; _showOtpBanner = false;
    });
  }

  Future<void> _skip() async {
    setState(() => _loading = true);
    try {
      await AppStateProvider.of(context).skipToApp();
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _detectLocation() async {
    setState(() { _gettingLocation = true; _error = null; });
    try {
      bool serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) {
        setState(() => _location.text = 'Location services off');
        return;
      }
      LocationPermission permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }
      if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) {
        setState(() => _error = 'Location permission denied. You can type it manually.');
        return;
      }
      final pos = await Geolocator.getCurrentPosition(desiredAccuracy: LocationAccuracy.medium, timeLimit: const Duration(seconds: 8));
      String label = '${pos.latitude.toStringAsFixed(4)}, ${pos.longitude.toStringAsFixed(4)}';
      try {
        final res = await http.get(
          Uri.parse('https://nominatim.openstreetmap.org/reverse?format=json&lat=${pos.latitude}&lon=${pos.longitude}&zoom=14&addressdetails=1'),
          headers: {'User-Agent': 'AgriVyaanApp/1.0'},
        ).timeout(const Duration(seconds: 6));
        if (res.statusCode == 200) {
          final data = json.decode(res.body);
          final addr = (data['address'] as Map?) ?? {};
          final village = addr['village'] ?? addr['town'] ?? addr['hamlet'] ?? addr['suburb'] ?? addr['city'] ?? '';
          final district = addr['county'] ?? addr['state_district'] ?? '';
          final state = addr['state'] ?? '';
          final parts = [village, district, state].where((e) => e.toString().trim().isNotEmpty).map((e) => e.toString().trim()).toList();
          if (parts.isNotEmpty) label = parts.join(', ');
        }
      } catch (_) {}
      setState(() => _location.text = label);
    } catch (e) {
      setState(() => _error = 'Could not detect location. You can type it manually.');
    } finally {
      if (mounted) setState(() => _gettingLocation = false);
    }
  }

  void _showTopOtp(String code) {
    setState(() { _currentOtp = code; _showOtpBanner = true; });
    _bannerTimer?.cancel();
    _bannerTimer = Timer(const Duration(milliseconds: 1800), () {
      if (!mounted) return;
      setState(() { _otp.text = code; _showOtpBanner = false; });
      _verifyAndContinue();
    });
  }

  void _next() {
    FocusScope.of(context).unfocus();
    setState(() => _error = null);
    if (_isLogin) {
      if (_step == 0) {
        if (_phone.text.trim().length < 10) { setState(() => _error = 'Enter a valid phone number'); return; }
        setState(() => _step = 1);
        _showTopOtp(_generateOtp());
      }
      return;
    }
    // register steps
    if (_step == 0) {
      if (_name.text.trim().isEmpty) { setState(() => _error = 'Enter your name'); return; }
      setState(() => _step = 1);
      _detectLocation(); // auto fill
    } else if (_step == 1) {
      if (_location.text.trim().isEmpty) { setState(() => _error = 'Enter location or tap detect'); return; }
      setState(() => _step = 2);
    } else if (_step == 2) {
      if (_phone.text.trim().length < 10) { setState(() => _error = 'Enter a valid phone number'); return; }
      setState(() => _step = 3);
      _showTopOtp(_generateOtp());
    }
  }

  void _back() {
    if (_step == 0) return;
    setState(() { _step -= 1; _error = null; });
  }

  Future<void> _verifyAndContinue() async {
    final app = AppStateProvider.of(context);
    final phone = _phone.text.trim();
    final code = _otp.text.trim();
    if (code.length < 6) { setState(() => _error = 'Enter the 6-digit code'); return; }
    setState(() { _loading = true; _error = null; });
    try {
      if (_isLogin) {
        await app.loginWithBackend(phone: phone, pin: _backendPin);
      } else {
        final parts = _location.text.split(',').map((e) => e.trim()).where((e) => e.isNotEmpty).toList();
        await app.registerWithBackend(
          name: _name.text.trim(),
          phone: phone,
          pin: _backendPin,
          village: parts.isNotEmpty ? parts[0] : _location.text.trim(),
          district: parts.length > 1 ? parts[1] : null,
          state: parts.length > 2 ? parts[2] : null,
        );
      }
    } catch (e) {
      final msg = e.toString().replaceFirst('Exception: ', '');
      setState(() {
        _error = (_isLogin && msg.toLowerCase().contains('invalid'))
            ? 'No account found. Tap Create account.'
            : msg;
        _loading = false;
      });
      return;
    }
    if (mounted) setState(() => _loading = false);
  }

  @override
  Widget build(BuildContext context) {
    final isOtpStep = (_isLogin && _step == 1) || (!_isLogin && _step == 3);
    return Scaffold(
      backgroundColor: const Color(0xFFF7FAFC),
      body: Stack(
        children: [
          SafeArea(
            child: Column(
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(8, 8, 8, 0),
                  child: Row(
                    children: [
                      if (_step > 0)
                        IconButton(onPressed: _loading ? null : _back, icon: const Icon(Icons.arrow_back_rounded))
                      else const SizedBox(width: 48),
                      const Spacer(),
                      TextButton(onPressed: _loading ? null : _skip, child: const Text('Skip')),
                    ],
                  ),
                ),
                Expanded(
                  child: Center(
                    child: SingleChildScrollView(
                      padding: const EdgeInsets.fromLTRB(24, 8, 24, 24),
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 420),
                        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                          const Text('AgriVyaan', textAlign: TextAlign.center,
                              style: TextStyle(fontSize: 30, fontWeight: FontWeight.w800, color: Color(0xFF102A43))),
                          const SizedBox(height: 18),
                          Container(
                            padding: const EdgeInsets.all(4),
                            decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(14), border: Border.all(color: const Color(0xFFD9EAF7))),
                            child: Row(children: [_toggle('Sign in', true), _toggle('Create account', false)]),
                          ),
                          const SizedBox(height: 22),
                          _progress(),
                          const SizedBox(height: 22),
                          Text(_stepTitle, style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: Color(0xFF102A43))),
                          const SizedBox(height: 6),
                          Text(_stepSub, style: const TextStyle(fontSize: 14, color: Color(0xFF627D98))),
                          const SizedBox(height: 22),
                          AnimatedSwitcher(duration: const Duration(milliseconds: 220), child: _stepContent()),
                          if (_error != null) ...[
                            const SizedBox(height: 12),
                            Container(
                              padding: const EdgeInsets.all(12),
                              decoration: BoxDecoration(color: const Color(0xFFFFF1F0), borderRadius: BorderRadius.circular(10)),
                              child: Text(_error!, style: const TextStyle(color: Color(0xFFB42318), fontSize: 13)),
                            ),
                          ],
                          const SizedBox(height: 18),
                          SizedBox(
                            height: 52,
                            child: ElevatedButton(
                              onPressed: _loading ? null : (isOtpStep ? _verifyAndContinue : _next),
                              style: ElevatedButton.styleFrom(backgroundColor: AppTheme.primaryBlue, foregroundColor: Colors.white, elevation: 0,
                                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14))),
                              child: _loading
                                  ? const SizedBox(height: 22, width: 22, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                                  : Text(isOtpStep ? 'Continue' : (_step == (_totalSteps - 2) ? 'Get code' : 'Next'), style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
                            ),
                          ),
                          const SizedBox(height: 10),
                          const Text('Farm details can be added later inside the app.', textAlign: TextAlign.center,
                              style: TextStyle(fontSize: 12, color: Color(0xFF7B8794))),
                        ]),
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),

          // Top OTP banner
          AnimatedPositioned(
            duration: const Duration(milliseconds: 320), curve: Curves.easeOutCubic,
            top: _showOtpBanner ? 0 : -140, left: 0, right: 0,
            child: SafeArea(child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
              child: Material(elevation: 8, borderRadius: BorderRadius.circular(16), color: Colors.white,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                  decoration: BoxDecoration(borderRadius: BorderRadius.circular(16), border: Border.all(color: const Color(0xFFB7E4C7))),
                  child: Row(children: [
                    Container(padding: const EdgeInsets.all(8), decoration: BoxDecoration(color: const Color(0xFFEAF9F0), borderRadius: BorderRadius.circular(10)),
                        child: const Icon(Icons.sms_rounded, color: Color(0xFF2D9F6A))),
                    const SizedBox(width: 12),
                    Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
                      const Text('Your OTP code is', style: TextStyle(fontSize: 12, color: Color(0xFF627D98))),
                      const SizedBox(height: 2),
                      Text(_currentOtp.isEmpty ? '------' : _currentOtp, style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800, letterSpacing: 4, color: Color(0xFF102A43))),
                    ])),
                    const Text('Auto-filling...', style: TextStyle(fontSize: 12, color: Color(0xFF2D9F6A), fontWeight: FontWeight.w600)),
                  ]),
                ),
              ),
            )),
          ),
        ],
      ),
    );
  }

  Widget _progress() {
    return Row(children: List.generate(_totalSteps, (i) {
      final active = i <= _step;
      return Expanded(child: Container(
        margin: EdgeInsets.only(right: i == _totalSteps - 1 ? 0 : 6),
        height: 5,
        decoration: BoxDecoration(color: active ? AppTheme.primaryBlue : const Color(0xFFD9EAF7), borderRadius: BorderRadius.circular(999)),
      ));
    }));
  }

  Widget _stepContent() {
    if (_isLogin) {
      if (_step == 0) return _field(key: const ValueKey('l_phone'), c: _phone, label: 'Phone number', icon: Icons.phone_outlined,
          keyboard: TextInputType.phone, maxLen: 10, formatters: [FilteringTextInputFormatter.digitsOnly]);
      return _field(key: const ValueKey('l_otp'), c: _otp, label: '6-digit code', icon: Icons.lock_outline,
          keyboard: TextInputType.number, maxLen: 6, formatters: [FilteringTextInputFormatter.digitsOnly]);
    }
    switch (_step) {
      case 0:
        return _field(key: const ValueKey('r_name'), c: _name, label: 'Full name', icon: Icons.person_outline);
      case 1:
        return Column(key: const ValueKey('r_loc'), children: [
          _field(c: _location, label: 'Village / location', icon: Icons.location_on_outlined),
          const SizedBox(height: 10),
          Align(alignment: Alignment.centerLeft, child: TextButton.icon(
            onPressed: _gettingLocation ? null : _detectLocation,
            icon: _gettingLocation ? const SizedBox(width:16,height:16,child:CircularProgressIndicator(strokeWidth:2)) : const Icon(Icons.my_location_rounded),
            label: Text(_gettingLocation ? 'Detecting location...' : 'Use current location'),
          )),
        ]);
      case 2:
        return _field(key: const ValueKey('r_phone'), c: _phone, label: 'Phone number', icon: Icons.phone_outlined,
            keyboard: TextInputType.phone, maxLen: 10, formatters: [FilteringTextInputFormatter.digitsOnly]);
      default:
        return _field(key: const ValueKey('r_otp'), c: _otp, label: '6-digit code', icon: Icons.lock_outline,
            keyboard: TextInputType.number, maxLen: 6, formatters: [FilteringTextInputFormatter.digitsOnly]);
    }
  }

  Widget _toggle(String label, bool loginMode) {
    final active = _isLogin == loginMode;
    return Expanded(child: GestureDetector(
      onTap: () => _resetFlow(login: loginMode),
      child: AnimatedContainer(duration: const Duration(milliseconds: 180), padding: const EdgeInsets.symmetric(vertical: 12),
        decoration: BoxDecoration(color: active ? AppTheme.primaryBlue : Colors.transparent, borderRadius: BorderRadius.circular(10)),
        child: Text(label, textAlign: TextAlign.center, style: TextStyle(fontWeight: FontWeight.w600, color: active ? Colors.white : const Color(0xFF627D98)))),
    ));
  }

  Widget _field({Key? key, required TextEditingController c, required String label, required IconData icon,
      TextInputType? keyboard, int? maxLen, List<TextInputFormatter>? formatters}) {
    return TextField(
      key: key, controller: c, keyboardType: keyboard, maxLength: maxLen, inputFormatters: formatters,
      decoration: InputDecoration(
        labelText: label, prefixIcon: Icon(icon, color: const Color(0xFF7B8794)),
        filled: true, fillColor: Colors.white, counterText: '',
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: Color(0xFFD9EAF7))),
        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: Color(0xFFD9EAF7))),
        focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: AppTheme.primaryBlue, width: 1.4)),
      ),
    );
  }
}
