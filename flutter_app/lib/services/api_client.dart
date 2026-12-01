import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';

import '../models/triage_models.dart';

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

class PharmaSafeApiClient {
  PharmaSafeApiClient({
    required this.baseUrl,
    this.apiKey = '',
    http.Client? httpClient,
  }) : _client = httpClient ?? http.Client();

  final String baseUrl;
  final String apiKey;
  final http.Client _client;

  static const _offlineMessage =
      'Unable to reach PharmaSafe right now. Please check your connection and try again.';

  String get _cleanBaseUrl => baseUrl.trim().replaceAll(RegExp(r'/+$'), '');

  Uri _uri(String path) => Uri.parse('$_cleanBaseUrl$path');

  Map<String, String> _headers({bool isJson = false}) {
    final map = <String, String>{
      'Accept': 'application/json',
    };
    if (isJson) {
      map['Content-Type'] = 'application/json';
    }
    if (apiKey.trim().isNotEmpty) {
      map['X-API-Key'] = apiKey.trim();
    }
    return map;
  }

  Future<CatalogResponse> fetchCatalog() async {
    try {
      final resp = await _client
          .get(_uri('/mode1/catalog/'), headers: _headers())
          .timeout(const Duration(seconds: 10));
      final body = _decodeJson(resp);
      return CatalogResponse.fromJson(body);
    } on TimeoutException {
      throw const ApiException('Request timed out. Please try again.');
    } on SocketException {
      throw const ApiException(_offlineMessage);
    } catch (e) {
      if (e is ApiException) rethrow;
      throw const ApiException(_offlineMessage);
    }
  }

  Future<Mode1Response> analyzeMode1({
    required String symptomText,
    required List<String> symptomChips,
    required String bodyPart,
    double? durationDays,
    required List<String> reportedRedFlags,
    required bool pregnantOrNursing,
  }) async {
    try {
      final payload = <String, dynamic>{
        'symptom_text': symptomText.trim(),
        'symptom_chips': symptomChips,
        'body_part': bodyPart,
        'reported_red_flags': reportedRedFlags,
        'pregnant_or_nursing': pregnantOrNursing,
      };
      if (durationDays != null) {
        payload['duration_days'] = durationDays;
      }

      final resp = await _client
          .post(
            _uri('/mode1/triage/'),
            headers: _headers(isJson: true),
            body: jsonEncode(payload),
          )
          .timeout(const Duration(seconds: 20));
      final body = _decodeJson(resp);
      return Mode1Response.fromJson(body);
    } on TimeoutException {
      throw const ApiException('Symptom check timed out. Please try again.');
    } on SocketException {
      throw const ApiException(_offlineMessage);
    } catch (e) {
      if (e is ApiException) rethrow;
      throw ApiException('Could not complete symptom check: $e');
    }
  }

  Future<Mode2Response> analyzeMode2({
    required Uint8List imageBytes,
    required String filename,
    bool returnGradcam = true,
    List<String> reportedRedFlags = const [],
    bool? useTta,
  }) async {
    try {
      final req = http.MultipartRequest('POST', _uri('/mode2/analyze/'));
      req.headers.addAll(_headers());
      req.files.add(_buildImageMultipart(imageBytes, filename));
      req.fields['return_gradcam'] = returnGradcam ? 'true' : 'false';
      req.fields['reported_red_flags'] = jsonEncode(reportedRedFlags);
      if (useTta != null) {
        req.fields['use_tta'] = useTta ? 'true' : 'false';
      }

      final streamed = await _client
          .send(req)
          .timeout(const Duration(seconds: 45));
      final resp = await http.Response.fromStream(streamed);
      final body = _decodeJson(resp);
      return Mode2Response.fromJson(body);
    } on TimeoutException {
      throw const ApiException(
        'Analysis is taking longer than expected. Please try again.',
      );
    } on SocketException {
      throw const ApiException(_offlineMessage);
    } catch (e) {
      if (e is ApiException) rethrow;
      throw ApiException('Could not analyze photo: $e');
    }
  }

  Future<FusionResponse> analyzeFusion({
    required Uint8List imageBytes,
    required String filename,
    required String symptomText,
    required List<String> symptomChips,
    required String bodyPart,
    double? durationDays,
    List<String> reportedRedFlags = const [],
    bool pregnantOrNursing = false,
    bool returnGradcam = true,
  }) async {
    try {
      final req = http.MultipartRequest('POST', _uri('/fusion/analyze/'));
      req.headers.addAll(_headers());
      req.files.add(_buildImageMultipart(imageBytes, filename));
      req.fields['symptom_text'] = symptomText.trim();
      req.fields['symptom_chips'] = jsonEncode(symptomChips);
      req.fields['body_part'] = bodyPart;
      if (durationDays != null) {
        req.fields['duration_days'] = durationDays.toString();
      }
      req.fields['reported_red_flags'] = jsonEncode(reportedRedFlags);
      req.fields['pregnant_or_nursing'] = pregnantOrNursing ? 'true' : 'false';
      req.fields['return_gradcam'] = returnGradcam ? 'true' : 'false';

      final streamed = await _client
          .send(req)
          .timeout(const Duration(seconds: 45));
      final resp = await http.Response.fromStream(streamed);
      final body = _decodeJson(resp);
      return FusionResponse.fromJson(body);
    } on TimeoutException {
      throw const ApiException(
        'Analysis is taking longer than expected. Please try again.',
      );
    } on SocketException {
      throw const ApiException(_offlineMessage);
    } catch (e) {
      if (e is ApiException) rethrow;
      throw ApiException('Could not complete combined analysis: $e');
    }
  }

  Future<Mode3Response> analyzeMode3({
    required Uint8List imageBytes,
    required String filename,
    String? ageGroup,
    String? skinType,
    bool? sensitive,
    String? concern,
    bool pregnantOrNursing = false,
    bool returnGradcam = true,
    String? gradcamTrait,
  }) async {
    try {
      final req = http.MultipartRequest('POST', _uri('/mode3/analyze/'));
      req.headers.addAll(_headers());
      req.files.add(_buildImageMultipart(imageBytes, filename));
      if (ageGroup != null && ageGroup.isNotEmpty) {
        req.fields['age_group'] = ageGroup;
      }
      if (skinType != null && skinType.isNotEmpty) {
        req.fields['skin_type'] = skinType;
      }
      if (sensitive != null) {
        req.fields['sensitive'] = sensitive ? 'true' : 'false';
      }
      if (concern != null && concern.isNotEmpty) {
        req.fields['concern'] = concern;
      }
      req.fields['pregnant_or_nursing'] = pregnantOrNursing ? 'true' : 'false';
      req.fields['return_gradcam'] = returnGradcam ? 'true' : 'false';
      if (gradcamTrait != null && gradcamTrait.isNotEmpty) {
        req.fields['gradcam_trait'] = gradcamTrait;
      }

      final streamed = await _client
          .send(req)
          .timeout(const Duration(seconds: 45));
      final resp = await http.Response.fromStream(streamed);
      final body = _decodeJson(resp);
      return Mode3Response.fromJson(body);
    } on TimeoutException {
      throw const ApiException(
        'Face analysis timed out. Please try again.',
      );
    } on SocketException {
      throw const ApiException(_offlineMessage);
    } catch (e) {
      if (e is ApiException) rethrow;
      throw ApiException('Could not build skincare routine: $e');
    }
  }

  http.MultipartFile _buildImageMultipart(Uint8List bytes, String filename) {
    final lower = filename.toLowerCase();
    var safeName = filename.isEmpty ? 'upload.jpg' : filename;
    MediaType mediaType = MediaType('image', 'jpeg');
    if (lower.endsWith('.png')) {
      mediaType = MediaType('image', 'png');
    } else if (lower.endsWith('.webp')) {
      mediaType = MediaType('image', 'webp');
    } else if (lower.endsWith('.bmp')) {
      mediaType = MediaType('image', 'bmp');
    } else if (!lower.endsWith('.jpg') && !lower.endsWith('.jpeg')) {
      safeName = '$safeName.jpg';
    }
    return http.MultipartFile.fromBytes(
      'image',
      bytes,
      filename: safeName,
      contentType: mediaType,
    );
  }

  Map<String, dynamic> _decodeJson(http.Response resp) {
    Map<String, dynamic> decoded = {};
    if (resp.body.isNotEmpty) {
      try {
        final raw = jsonDecode(resp.body);
        if (raw is Map<String, dynamic>) {
          decoded = raw;
        }
      } catch (_) {
        // Non-JSON error body handled below
      }
    }

    if (resp.statusCode >= 200 && resp.statusCode < 300) {
      return decoded;
    }

    if (resp.statusCode == 401 || resp.statusCode == 403) {
      throw const ApiException(
        'Service authorization failed. Please try again later.',
        statusCode: 403,
      );
    }
    if (resp.statusCode == 429) {
      throw const ApiException(
        'Too many requests in a short time. Please wait a minute and retry.',
        statusCode: 429,
      );
    }
    if (resp.statusCode == 400) {
      final msg = _extractErrorMessage(decoded) ??
          'Please check your inputs or choose a valid JPEG/PNG image.';
      throw ApiException(msg, statusCode: 400);
    }

    final detail = _extractErrorMessage(decoded) ??
        'PharmaSafe service is temporarily unavailable (${resp.statusCode}).';
    throw ApiException(detail, statusCode: resp.statusCode);
  }

  String? _extractErrorMessage(Map<String, dynamic> decoded) {
    if (decoded.isEmpty) return null;
    if (decoded['message'] != null) return decoded['message'].toString();
    if (decoded['detail'] != null) return decoded['detail'].toString();
    for (final entry in decoded.entries) {
      final v = entry.value;
      if (v is List && v.isNotEmpty) return '${entry.key}: ${v.first}';
      if (v is String && v.isNotEmpty) return '${entry.key}: $v';
    }
    return null;
  }

  void dispose() {
    _client.close();
  }
}
