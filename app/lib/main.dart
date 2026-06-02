import 'package:app_links/app_links.dart';
import 'package:flutter/material.dart' hide Hero;

import 'config.dart';
import 'models/hero.dart';
import 'services/api_client.dart';
import 'ui/voice_screen.dart';

void main() {
  runApp(const LolmApp());
}

class LolmApp extends StatefulWidget {
  const LolmApp({super.key});
  @override
  State<LolmApp> createState() => _LolmAppState();
}

class _LolmAppState extends State<LolmApp> {
  final ApiClient _api = ApiClient(baseUrl: apiBaseUrl);
  final AppLinks _appLinks = AppLinks();
  final GlobalKey<NavigatorState> _navKey = GlobalKey<NavigatorState>();
  List<Hero> _heroes = [];
  bool _ready = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
    _appLinks.uriLinkStream.listen((uri) {
      if (uri.host == 'voice') _openVoice(autoStart: true);
    });
  }

  Future<void> _load() async {
    try {
      _heroes = await _api.fetchHeroes();
      setState(() => _ready = true);
      // Cold-start: if the app was launched via lolmpick://voice, open voice now.
      final initial = await _appLinks.getInitialLink();
      if (initial != null && initial.host == 'voice') {
        _openVoice(autoStart: true);
      }
    } catch (e) {
      setState(() => _error = '$e');
    }
  }

  void _openVoice({bool autoStart = false}) {
    if (!_ready) return;
    _navKey.currentState?.push(MaterialPageRoute(
      builder: (_) => VoiceScreen(apiClient: _api, heroes: _heroes, autoStart: autoStart),
    ));
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      navigatorKey: _navKey,
      title: 'LOLM 选人建议',
      theme: ThemeData(colorSchemeSeed: Colors.indigo, useMaterial3: true),
      home: Scaffold(
        appBar: AppBar(title: const Text('LOLM 选人建议')),
        body: Center(
          child: _error != null
              ? Text('加载失败：$_error')
              : !_ready
                  ? const CircularProgressIndicator()
                  : FilledButton.icon(
                      onPressed: () => _openVoice(autoStart: false),
                      icon: const Icon(Icons.mic),
                      label: const Text('开始选人建议'),
                    ),
        ),
      ),
    );
  }
}
