import 'package:flutter/foundation.dart';

/// Shared bridge between the voice agent and real form screens.
///
/// The agent emits `prefill_form` UI commands with slot values. Those values
/// are stored here and pushed to the live [TextEditingController]s of the open
/// form screen (crop / field) so the user sees the form filling in real time.
class AgentFormBridge extends ChangeNotifier {
  AgentFormBridge._();
  static final AgentFormBridge instance = AgentFormBridge._();

  final Map<String, Map<String, dynamic>> _forms = {};

  Map<String, dynamic> valuesFor(String form) {
    return Map<String, dynamic>.unmodifiable(_forms[form] ?? const {});
  }

  void apply(String form, Map<String, dynamic> values) {
    final current = <String, dynamic>{...?_forms[form]};
    values.forEach((key, value) {
      if (value != null) current[key] = value;
    });
    _forms[form] = current;
    notifyListeners();
  }

  void clear(String form) {
    if (_forms.remove(form) != null) notifyListeners();
  }
}
