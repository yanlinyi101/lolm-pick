import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:lolmpick/services/api_client.dart';

void main() {
  test('fetchHeroes parses hero list', () async {
    final mock = MockClient((req) async {
      expect(req.url.path, '/heroes');
      return http.Response(
        jsonEncode([
          {'hero_id': '10001', 'name_zh': '盖伦', 'title': 't', 'alias': 'gailun', 'roles': ['战士'], 'avatar_url': 'u'},
        ]),
        200,
        headers: {'content-type': 'application/json'},
      );
    });
    final client = ApiClient(baseUrl: 'http://test', httpClient: mock);
    final heroes = await client.fetchHeroes();
    expect(heroes.length, 1);
    expect(heroes.first.nameZh, '盖伦');
  });

  test('recommend posts enemy_heroes and parses recommendations', () async {
    final mock = MockClient((req) async {
      expect(req.url.path, '/picks/recommend');
      final body = jsonDecode(req.body) as Map<String, dynamic>;
      expect(body['enemy_heroes'], ['10001']);
      expect(body['role'], 5);
      return http.Response(
        jsonEncode({
          'push_sent': false,
          'recommendations': [
            {'hero_id': '10049', 'name_zh': '希瓦娜', 'avatar_url': 'u', 'final_score': 0.58,
             'counter_score': 0.61, 'winrate_score': 0.52, 'matchups': []},
          ],
        }),
        200,
        headers: {'content-type': 'application/json'},
      );
    });
    final client = ApiClient(baseUrl: 'http://test', httpClient: mock);
    final recs = await client.recommend(enemyHeroes: ['10001'], role: 5, tier: 1);
    expect(recs.length, 1);
    expect(recs.first.heroId, '10049');
  });

  test('recommend throws on non-200', () async {
    final mock = MockClient((req) async => http.Response('err', 500));
    final client = ApiClient(baseUrl: 'http://test', httpClient: mock);
    expect(() => client.recommend(enemyHeroes: ['10001']), throwsA(isA<ApiException>()));
  });
}
