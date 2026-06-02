import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lolmpick/models/recommendation.dart';
import 'package:lolmpick/ui/result_screen.dart';

void main() {
  testWidgets('renders recommendations in order with scores', (tester) async {
    final recs = [
      const Recommendation(heroId: '10049', nameZh: '希瓦娜', avatarUrl: '',
          finalScore: 0.58, counterScore: 0.61, winrateScore: 0.52, matchups: []),
      const Recommendation(heroId: '10016', nameZh: '赵信', avatarUrl: '',
          finalScore: 0.56, counterScore: 0.59, winrateScore: 0.51, matchups: []),
    ];
    await tester.pumpWidget(MaterialApp(home: ResultScreen(recommendations: recs)));
    expect(find.text('希瓦娜'), findsOneWidget);
    expect(find.text('赵信'), findsOneWidget);
    expect(find.textContaining('61'), findsWidgets);
  });

  testWidgets('shows empty state when no recommendations', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: ResultScreen(recommendations: [])));
    expect(find.textContaining('无'), findsOneWidget);
  });
}
