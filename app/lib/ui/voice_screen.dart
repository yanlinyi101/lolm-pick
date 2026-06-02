import 'package:flutter/material.dart' hide Hero;
import 'package:speech_to_text/speech_to_text.dart';

import '../models/hero.dart';
import '../services/api_client.dart';
import '../services/hero_matcher.dart';
import 'result_screen.dart';

class VoiceScreen extends StatefulWidget {
  final ApiClient apiClient;
  final List<Hero> heroes;
  final bool autoStart;
  const VoiceScreen({
    super.key,
    required this.apiClient,
    required this.heroes,
    this.autoStart = false,
  });

  @override
  State<VoiceScreen> createState() => _VoiceScreenState();
}

class _VoiceScreenState extends State<VoiceScreen> {
  final SpeechToText _speech = SpeechToText();
  late final HeroMatcher _matcher = HeroMatcher(widget.heroes);
  bool _available = false;
  bool _listening = false;
  String _recognized = '';
  List<String> _matchedIds = [];
  int _role = 5; // selected lane (default jungle), changeable via the selector
  bool _loading = false;

  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    _available = await _speech.initialize();
    setState(() {});
    if (widget.autoStart && _available) _startListening();
  }

  Hero? _heroById(String id) {
    for (final h in widget.heroes) {
      if (h.heroId == id) return h;
    }
    return null;
  }

  void _startListening() {
    if (!_available) return;
    setState(() => _listening = true);
    _speech.listen(
      localeId: 'zh_CN',
      onResult: (r) {
        setState(() {
          _recognized = r.recognizedWords;
          _matchedIds = _matcher.match(_recognized);
        });
      },
    );
  }

  void _stopListening() {
    _speech.stop();
    setState(() => _listening = false);
  }

  Future<void> _submit() async {
    setState(() => _loading = true);
    try {
      final recs = await widget.apiClient
          .recommend(enemyHeroes: _matchedIds, role: _role, tier: 1);
      if (!mounted) return;
      Navigator.of(context).push(
        MaterialPageRoute(builder: (_) => ResultScreen(recommendations: recs)),
      );
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('请求失败：$e')));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('说出对方英雄')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(_available ? (_listening ? '正在聆听…' : '点击麦克风开始') : '语音不可用',
                textAlign: TextAlign.center),
            const SizedBox(height: 12),
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: SegmentedButton<int>(
                segments: const [
                  ButtonSegment(value: 2, label: Text('上单')),
                  ButtonSegment(value: 5, label: Text('打野')),
                  ButtonSegment(value: 1, label: Text('中路')),
                  ButtonSegment(value: 3, label: Text('下路')),
                  ButtonSegment(value: 4, label: Text('辅助')),
                ],
                selected: {_role},
                onSelectionChanged: (s) => setState(() => _role = s.first),
                showSelectedIcon: false,
              ),
            ),
            const SizedBox(height: 12),
            Text(_recognized, style: const TextStyle(fontSize: 18), textAlign: TextAlign.center),
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              children: _matchedIds.map((id) {
                final h = _heroById(id);
                return Chip(
                  label: Text(h?.nameZh ?? id),
                  onDeleted: () => setState(() => _matchedIds.remove(id)),
                );
              }).toList(),
            ),
            const Spacer(),
            FloatingActionButton(
              onPressed: _listening ? _stopListening : _startListening,
              child: Icon(_listening ? Icons.stop : Icons.mic),
            ),
            const SizedBox(height: 12),
            FilledButton(
              onPressed: (_matchedIds.isEmpty || _loading) ? null : _submit,
              child: _loading
                  ? const SizedBox(height: 18, width: 18, child: CircularProgressIndicator(strokeWidth: 2))
                  : Text('获取建议（${_matchedIds.length}）'),
            ),
          ],
        ),
      ),
    );
  }
}
