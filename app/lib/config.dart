/// Backend base URL. Override at build time with:
///   flutter build ipa --dart-define=API_BASE_URL=https://your.host
const String apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://localhost:8000',
);
