import 'dart:convert';
import 'dart:typed_data';

class HealthStatus {
  const HealthStatus({
    required this.status,
    required this.service,
    required this.registeredVersions,
    this.cudaAvailable,
    this.device,
  });

  final String status;
  final String service;
  final Map<String, String> registeredVersions;
  final bool? cudaAvailable;
  final String? device;

  factory HealthStatus.fromJson(Map<String, dynamic> json) {
    final rawVersions =
        json['registered_versions'] as Map<String, dynamic>? ?? {};
    return HealthStatus(
      status: json['status']?.toString() ?? 'unknown',
      service: json['service']?.toString() ?? 'pharmasafe-api',
      registeredVersions: rawVersions.map(
        (k, v) => MapEntry(k, v?.toString() ?? ''),
      ),
      cudaAvailable: json['cuda_available'] as bool?,
      device: json['device']?.toString(),
    );
  }
}

class SymptomChip {
  const SymptomChip({required this.id, required this.label});

  final String id;
  final String label;

  factory SymptomChip.fromJson(Map<String, dynamic> json) {
    return SymptomChip(
      id: json['id']?.toString() ?? '',
      label: json['label']?.toString() ?? '',
    );
  }
}

class Mode3QuizOptions {
  const Mode3QuizOptions({
    required this.ageGroups,
    required this.skinTypes,
    required this.concerns,
  });

  final List<String> ageGroups;
  final List<String> skinTypes;
  final List<String> concerns;

  factory Mode3QuizOptions.fromJson(Map<String, dynamic> json) {
    return Mode3QuizOptions(
      ageGroups: _stringList(json['age_groups']),
      skinTypes: _stringList(json['skin_types']),
      concerns: _stringList(json['concerns']),
    );
  }

  static const fallback = Mode3QuizOptions(
    ageGroups: ['14-18', '19-24', '25-36', '37-45', '45+'],
    skinTypes: ['Normal', 'Dry', 'Oily', 'Combination'],
    concerns: [
      'Acne',
      'Whiteheads / Blackheads',
      'Dark Spots',
      'Hyperpigmentation',
      'Dullness',
      'Sun Tan',
      'Redness',
      'Open Pores',
      'Dark Circles',
      'Wrinkles',
    ],
  );
}

class CatalogResponse {
  const CatalogResponse({
    required this.symptomChips,
    required this.redFlagChips,
    required this.bodyParts,
    required this.mode3QuizOptions,
  });

  final List<SymptomChip> symptomChips;
  final List<String> redFlagChips;
  final List<String> bodyParts;
  final Mode3QuizOptions mode3QuizOptions;

  factory CatalogResponse.fromJson(Map<String, dynamic> json) {
    final chipsRaw = json['symptom_chips'] as List<dynamic>? ?? [];
    final quizRaw = json['mode3_quiz_options'] as Map<String, dynamic>?;
    return CatalogResponse(
      symptomChips: chipsRaw
          .whereType<Map<String, dynamic>>()
          .map(SymptomChip.fromJson)
          .toList(),
      redFlagChips: _stringList(json['red_flag_chips']),
      bodyParts: _stringList(json['body_parts']),
      mode3QuizOptions: quizRaw != null
          ? Mode3QuizOptions.fromJson(quizRaw)
          : Mode3QuizOptions.fallback,
    );
  }

  /// Offline fallback matching `services/mode1_triage.py` so UI works immediately.
  static const fallback = CatalogResponse(
    symptomChips: [
      SymptomChip(id: 'itchy', label: 'Itchy'),
      SymptomChip(id: 'intense_night_itch', label: 'Intense Night Itching'),
      SymptomChip(id: 'redness', label: 'Redness / Inflammation'),
      SymptomChip(id: 'raised_patch', label: 'Raised / Thickened Patch'),
      SymptomChip(id: 'discolored_patch', label: 'Patch of Changed Skin Color'),
      SymptomChip(id: 'ring_border', label: 'Ring-Shaped / Raised Edge'),
      SymptomChip(id: 'scaly_flaky', label: 'Scaly / Flaky'),
      SymptomChip(id: 'thick_scaly_plaque', label: 'Thick Scaly Plaque'),
      SymptomChip(id: 'dry_cracked', label: 'Dry / Cracked Skin'),
      SymptomChip(id: 'blisters_fluid', label: 'Fluid-Filled Blisters'),
      SymptomChip(id: 'painful_tingling', label: 'Burning / Nerve Tingling'),
      SymptomChip(id: 'one_sided_rash', label: 'One-Sided Band Rash'),
      SymptomChip(id: 'pus_bumps', label: 'Pus Bumps / Boils'),
      SymptomChip(id: 'crusting_oozing', label: 'Yellow Crust / Oozing'),
      SymptomChip(id: 'spreading_redness', label: 'Spreading Warm Redness'),
      SymptomChip(id: 'hives_welts', label: 'Raised Hives / Welts'),
      SymptomChip(id: 'white_patches', label: 'Pale / White Patches'),
      SymptomChip(id: 'clogged_pores', label: 'Blackheads / Clogged Pores'),
      SymptomChip(id: 'painful_burn', label: 'Heat / Sun / Chemical Burn'),
      SymptomChip(id: 'raw_broken_skin', label: 'Scrape / Raw Skin'),
      SymptomChip(id: 'open_wound', label: 'Open Cut / Laceration'),
      SymptomChip(id: 'bleeding', label: 'Bleeding'),
      SymptomChip(id: 'swelling', label: 'Swelling'),
      SymptomChip(id: 'fever', label: 'Fever'),
      SymptomChip(id: 'cough_cold_eyes', label: 'Cough / Cold / Red Eyes'),
      SymptomChip(id: 'sore_throat', label: 'Sore Throat'),
      SymptomChip(id: 'mouth_sores', label: 'Mouth Sores'),
      SymptomChip(id: 'swollen_lymph_nodes', label: 'Swollen Glands'),
      SymptomChip(id: 'stomach_nausea', label: 'Nausea / Stomach Upset'),
      SymptomChip(id: 'headache_pain', label: 'Headache'),
      SymptomChip(id: 'joint_muscle_pain', label: 'Joint / Muscle Pain'),
      SymptomChip(id: 'skincare_routine', label: 'Skincare Routine / Glow'),
    ],
    redFlagChips: [
      'chest_pain_or_pressure',
      'confusion_or_fainting',
      'deep_uncontrolled_bleeding',
      'difficulty_breathing_or_swallowing',
      'eye_or_genital_involvement',
      'facial_or_lip_swelling',
      'high_fever',
      'immunocompromised_or_infant',
      'large_or_blistering_burn',
      'persistent_vomiting_or_blood',
      'pus_or_foul_drainage',
      'rapidly_spreading_redness_or_warmth',
      'severe_headache_stiff_neck',
    ],
    bodyParts: [
      'face_head',
      'scalp',
      'trunk',
      'groin_folds',
      'hands_feet',
      'arms_legs',
      'systemic_no_rash',
      'other',
    ],
    mode3QuizOptions: Mode3QuizOptions.fallback,
  );
}

class TopPrediction {
  const TopPrediction({
    required this.classId,
    required this.label,
    required this.probability,
  });

  final int classId;
  final String label;
  final double probability;

  factory TopPrediction.fromJson(Map<String, dynamic> json) {
    return TopPrediction(
      classId: (json['class_id'] as num?)?.toInt() ?? 0,
      label: json['label']?.toString() ?? 'unknown',
      probability: (json['probability'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class TriageGuidance {
  const TriageGuidance({
    required this.displayName,
    required this.category,
    required this.urgency,
    required this.urgencyEscalated,
    required this.contagious,
    required this.contagiousNote,
    required this.cautions,
    required this.firstAidAndCare,
    required this.otcGuidance,
    required this.doNotDo,
    required this.redFlags,
    required this.disclaimer,
    this.recommendedNextMode,
  });

  final String displayName;
  final String category;
  final String urgency;
  final bool urgencyEscalated;
  final bool? contagious;
  final String contagiousNote;
  final List<String> cautions;
  final List<String> firstAidAndCare;
  final List<String> otcGuidance;
  final List<String> doNotDo;
  final List<String> redFlags;
  final String disclaimer;
  final String? recommendedNextMode;

  factory TriageGuidance.fromJson(Map<String, dynamic> json) {
    return TriageGuidance(
      displayName:
          json['display_name']?.toString() ?? 'Skin Screening Guidance',
      category: json['category']?.toString() ?? '',
      urgency: json['urgency']?.toString() ?? 'pharmacist_or_gp',
      urgencyEscalated: json['urgency_escalated'] == true,
      contagious: json['contagious'] as bool?,
      contagiousNote: json['contagious_note']?.toString() ?? '',
      cautions: _stringList(json['cautions']),
      firstAidAndCare: _stringList(json['first_aid_and_care']),
      otcGuidance: _stringList(json['otc_guidance']),
      doNotDo: _stringList(json['do_not_do']),
      redFlags: _stringList(json['red_flags']),
      disclaimer:
          json['disclaimer']?.toString() ??
          'Informational screening only—consult a clinician or pharmacist.',
      recommendedNextMode: json['recommended_next_mode']?.toString(),
    );
  }
}

class ImageQualityReport {
  const ImageQualityReport({
    required this.passed,
    required this.qualityGrade,
    required this.width,
    required this.height,
    required this.blurScore,
    required this.meanBrightness,
    required this.skinPixelRatio,
    required this.warnings,
    required this.blockingReasons,
  });

  final bool passed;
  final String qualityGrade;
  final int width;
  final int height;
  final double blurScore;
  final double meanBrightness;
  final double skinPixelRatio;
  final List<String> warnings;
  final List<String> blockingReasons;

  factory ImageQualityReport.fromJson(Map<String, dynamic> json) {
    return ImageQualityReport(
      passed: json['passed'] == true,
      qualityGrade: json['quality_grade']?.toString() ?? 'unknown',
      width: (json['width'] as num?)?.toInt() ?? 0,
      height: (json['height'] as num?)?.toInt() ?? 0,
      blurScore: (json['blur_score'] as num?)?.toDouble() ?? 0.0,
      meanBrightness: (json['mean_brightness'] as num?)?.toDouble() ?? 0.0,
      skinPixelRatio: (json['skin_pixel_ratio'] as num?)?.toDouble() ?? 0.0,
      warnings: _stringList(json['warnings']),
      blockingReasons: _stringList(json['blocking_reasons']),
    );
  }
}

class Mode1Response {
  const Mode1Response({
    required this.status,
    required this.top1,
    required this.top3Differential,
    required this.recommendedNextMode,
    required this.triage,
    this.modelArchitecture,
    this.rawJson,
  });

  final String status;
  final TopPrediction? top1;
  final List<TopPrediction> top3Differential;
  final String recommendedNextMode;
  final TriageGuidance? triage;
  final String? modelArchitecture;
  final Map<String, dynamic>? rawJson;

  factory Mode1Response.fromJson(Map<String, dynamic> json) {
    final top1Map = json['top1'] as Map<String, dynamic>?;
    final top3Raw = json['top3_differential'] as List<dynamic>? ?? [];
    final triageMap = json['triage'] as Map<String, dynamic>?;
    return Mode1Response(
      status: json['status']?.toString() ?? 'uncertain',
      modelArchitecture: json['model_architecture']?.toString(),
      top1: top1Map != null ? TopPrediction.fromJson(top1Map) : null,
      top3Differential: top3Raw
          .whereType<Map<String, dynamic>>()
          .map(TopPrediction.fromJson)
          .toList(),
      recommendedNextMode:
          json['recommended_next_mode']?.toString() ?? 'clinician_visit',
      triage: triageMap != null ? TriageGuidance.fromJson(triageMap) : null,
      rawJson: json,
    );
  }
}

class Mode2Response {
  const Mode2Response({
    required this.status,
    required this.quality,
    required this.top1,
    required this.top3Differential,
    required this.triage,
    this.modelVersion,
    this.gradcamOverlayPngBase64,
    this.rawJson,
  });

  final String status;
  final String? modelVersion;
  final ImageQualityReport quality;
  final TopPrediction? top1;
  final List<TopPrediction> top3Differential;
  final TriageGuidance triage;
  final String? gradcamOverlayPngBase64;
  final Map<String, dynamic>? rawJson;

  bool get isRetakeRequired => status == 'retake_required' || !quality.passed;

  bool get isIrrelevantImage =>
      isRetakeRequired &&
      const {
        'computer_photo',
        'unsupported_photo',
        'insufficient_skin',
      }.contains(rawJson?['reason']);

  Uint8List? get gradcamBytes {
    final raw = gradcamOverlayPngBase64;
    if (raw == null || raw.isEmpty) return null;
    try {
      return base64Decode(raw);
    } catch (_) {
      return null;
    }
  }

  factory Mode2Response.fromJson(Map<String, dynamic> json) {
    final top1Map = json['top1'] as Map<String, dynamic>?;
    final top3Raw = json['top3_differential'] as List<dynamic>? ?? [];
    final qualityMap = json['quality'] as Map<String, dynamic>? ?? {};
    final triageMap = json['triage'] as Map<String, dynamic>? ?? {};
    return Mode2Response(
      status: json['status']?.toString() ?? 'uncertain',
      modelVersion: json['model_version']?.toString(),
      quality: ImageQualityReport.fromJson(qualityMap),
      top1: top1Map != null ? TopPrediction.fromJson(top1Map) : null,
      top3Differential: top3Raw
          .whereType<Map<String, dynamic>>()
          .map(TopPrediction.fromJson)
          .toList(),
      triage: TriageGuidance.fromJson(triageMap),
      gradcamOverlayPngBase64: json['gradcam_overlay_png_base64']?.toString(),
      rawJson: json,
    );
  }
}

class Mode3Trait {
  const Mode3Trait({
    required this.traitId,
    required this.trait,
    required this.displayName,
    required this.probability,
    required this.threshold,
    required this.detected,
  });

  final int traitId;
  final String trait;
  final String displayName;
  final double probability;
  final double threshold;
  final bool detected;

  factory Mode3Trait.fromJson(Map<String, dynamic> json) {
    return Mode3Trait(
      traitId: (json['trait_id'] as num?)?.toInt() ?? 0,
      trait: json['trait']?.toString() ?? '',
      displayName: json['display_name']?.toString() ?? '',
      probability: (json['probability'] as num?)?.toDouble() ?? 0.0,
      threshold: (json['threshold'] as num?)?.toDouble() ?? 0.5,
      detected: json['detected'] == true,
    );
  }
}

class ActiveIngredientStep {
  const ActiveIngredientStep({
    required this.ingredient,
    required this.concentration,
  });

  final String ingredient;
  final String concentration;

  factory ActiveIngredientStep.fromJson(Map<String, dynamic> json) {
    return ActiveIngredientStep(
      ingredient: json['ingredient']?.toString() ?? '',
      concentration: json['concentration']?.toString() ?? '',
    );
  }

  Map<String, dynamic> toJson() => {
    'ingredient': ingredient,
    'concentration': concentration,
  };
}

class AmRoutine {
  const AmRoutine({
    required this.step1Cleanse,
    required this.step2Actives,
    required this.step3Moisturize,
    required this.step4Protect,
  });

  final String step1Cleanse;
  final List<ActiveIngredientStep> step2Actives;
  final String step3Moisturize;
  final String step4Protect;

  factory AmRoutine.fromJson(Map<String, dynamic> json) {
    final activesRaw = json['step_2_actives'] as List<dynamic>? ?? [];
    return AmRoutine(
      step1Cleanse: json['step_1_cleanse']?.toString() ?? '',
      step2Actives: activesRaw
          .whereType<Map<String, dynamic>>()
          .map(ActiveIngredientStep.fromJson)
          .toList(),
      step3Moisturize: json['step_3_moisturize']?.toString() ?? '',
      step4Protect: json['step_4_protect']?.toString() ?? '',
    );
  }
}

class PmSchedule {
  const PmSchedule({
    required this.mode,
    required this.nightA,
    required this.nightB,
    required this.note,
  });

  final String mode; // "nightly" | "start_3x_weekly" | "alternating_nights"
  final List<ActiveIngredientStep> nightA;
  final List<ActiveIngredientStep> nightB;
  final String note;

  bool get isAlternating => mode == 'alternating_nights' && nightB.isNotEmpty;

  factory PmSchedule.fromJson(Map<String, dynamic> json) {
    final nightARaw = json['night_a'] as List<dynamic>? ?? [];
    final nightBRaw = json['night_b'] as List<dynamic>? ?? [];
    return PmSchedule(
      mode: json['mode']?.toString() ?? 'nightly',
      nightA: nightARaw
          .whereType<Map<String, dynamic>>()
          .map(ActiveIngredientStep.fromJson)
          .toList(),
      nightB: nightBRaw
          .whereType<Map<String, dynamic>>()
          .map(ActiveIngredientStep.fromJson)
          .toList(),
      note: json['note']?.toString() ?? '',
    );
  }
}

class PmRoutine {
  const PmRoutine({
    required this.step1Cleanse,
    required this.step2Schedule,
    required this.step3Moisturize,
  });

  final String step1Cleanse;
  final PmSchedule step2Schedule;
  final String step3Moisturize;

  factory PmRoutine.fromJson(Map<String, dynamic> json) {
    final schedMap = json['step_2_schedule'] as Map<String, dynamic>? ?? {};
    return PmRoutine(
      step1Cleanse: json['step_1_cleanse']?.toString() ?? '',
      step2Schedule: PmSchedule.fromJson(schedMap),
      step3Moisturize: json['step_3_moisturize']?.toString() ?? '',
    );
  }
}

class SkincareRoutine {
  const SkincareRoutine({
    required this.inferredProfile,
    required this.targetedTraits,
    required this.amRoutine,
    required this.pmRoutine,
    required this.activeConflictsResolved,
    required this.safetyWarnings,
    required this.disclaimer,
  });

  final Map<String, dynamic> inferredProfile;
  final List<String> targetedTraits;
  final AmRoutine amRoutine;
  final PmRoutine pmRoutine;
  final List<String> activeConflictsResolved;
  final List<String> safetyWarnings;
  final String disclaimer;

  factory SkincareRoutine.fromJson(Map<String, dynamic> json) {
    final targetedRaw = json['targeted_traits'] as List<dynamic>? ?? [];
    final targeted = targetedRaw
        .whereType<Map<String, dynamic>>()
        .map(
          (e) => e['display_name']?.toString() ?? e['trait']?.toString() ?? '',
        )
        .where((s) => s.isNotEmpty)
        .toList();

    return SkincareRoutine(
      inferredProfile: json['inferred_profile'] as Map<String, dynamic>? ?? {},
      targetedTraits: targeted,
      amRoutine: AmRoutine.fromJson(
        json['am_routine'] as Map<String, dynamic>? ?? {},
      ),
      pmRoutine: PmRoutine.fromJson(
        json['pm_routine'] as Map<String, dynamic>? ?? {},
      ),
      activeConflictsResolved: _stringList(json['active_conflicts_resolved']),
      safetyWarnings: _stringList(json['safety_warnings']),
      disclaimer:
          json['disclaimer']?.toString() ?? 'Cosmetic skincare guidance only.',
    );
  }
}

class Mode3Response {
  const Mode3Response({
    required this.status,
    required this.quality,
    required this.traits,
    required this.detectedTraits,
    required this.routine,
    this.modelVersion,
    this.gradcamTrait,
    this.gradcamOverlayPngBase64,
    this.rawJson,
  });

  final String status;
  final String? modelVersion;
  final ImageQualityReport quality;
  final List<Mode3Trait> traits;
  final List<String> detectedTraits;
  final SkincareRoutine? routine;
  final String? gradcamTrait;
  final String? gradcamOverlayPngBase64;
  final Map<String, dynamic>? rawJson;

  bool get isRetakeRequired => status == 'retake_required' || !quality.passed;

  Uint8List? get gradcamBytes {
    final raw = gradcamOverlayPngBase64;
    if (raw == null || raw.isEmpty) return null;
    try {
      return base64Decode(raw);
    } catch (_) {
      return null;
    }
  }

  factory Mode3Response.fromJson(Map<String, dynamic> json) {
    final traitsRaw = json['traits'] as List<dynamic>? ?? [];
    final routineMap = json['routine'] as Map<String, dynamic>?;
    return Mode3Response(
      status: json['status']?.toString() ?? 'ok',
      modelVersion: json['model_version']?.toString(),
      quality: ImageQualityReport.fromJson(
        json['quality'] as Map<String, dynamic>? ?? {},
      ),
      traits: traitsRaw
          .whereType<Map<String, dynamic>>()
          .map(Mode3Trait.fromJson)
          .toList(),
      detectedTraits: _stringList(json['detected_traits']),
      routine: routineMap != null ? SkincareRoutine.fromJson(routineMap) : null,
      gradcamTrait: json['gradcam_trait']?.toString(),
      gradcamOverlayPngBase64: json['gradcam_overlay_png_base64']?.toString(),
      rawJson: json,
    );
  }
}

class FusedScoreItem {
  const FusedScoreItem({required this.label, required this.fusedScore});

  final String label;
  final double fusedScore;

  factory FusedScoreItem.fromJson(Map<String, dynamic> json) {
    return FusedScoreItem(
      label: json['label']?.toString() ?? '',
      fusedScore: (json['fused_score'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class FusionSummary {
  const FusionSummary({
    required this.fusedTop3,
    required this.visualTop1,
    required this.symptomTop1,
    required this.agreement,
  });

  final List<FusedScoreItem> fusedTop3;
  final TopPrediction? visualTop1;
  final TopPrediction? symptomTop1;
  final bool agreement;

  factory FusionSummary.fromJson(Map<String, dynamic> json) {
    final fusedRaw = json['fused_top3'] as List<dynamic>? ?? [];
    final vMap = json['visual_top1'] as Map<String, dynamic>?;
    final sMap = json['symptom_top1'] as Map<String, dynamic>?;
    return FusionSummary(
      fusedTop3: fusedRaw
          .whereType<Map<String, dynamic>>()
          .map(FusedScoreItem.fromJson)
          .toList(),
      visualTop1: vMap != null ? TopPrediction.fromJson(vMap) : null,
      symptomTop1: sMap != null ? TopPrediction.fromJson(sMap) : null,
      agreement: json['agreement'] == true,
    );
  }
}

class FusionResponse {
  const FusionResponse({
    required this.mode1,
    required this.mode2,
    required this.fusion,
    this.rawJson,
  });

  final Mode1Response mode1;
  final Mode2Response mode2;
  final FusionSummary? fusion;
  final Map<String, dynamic>? rawJson;

  factory FusionResponse.fromJson(Map<String, dynamic> json) {
    final fusionMap = json['fusion'] as Map<String, dynamic>?;
    return FusionResponse(
      mode1: Mode1Response.fromJson(
        json['mode1'] as Map<String, dynamic>? ?? {},
      ),
      mode2: Mode2Response.fromJson(
        json['mode2'] as Map<String, dynamic>? ?? {},
      ),
      fusion: fusionMap != null ? FusionSummary.fromJson(fusionMap) : null,
      rawJson: json,
    );
  }
}

class SavedScanRecord {
  const SavedScanRecord({
    required this.id,
    required this.mode,
    required this.title,
    required this.urgency,
    required this.summary,
    required this.createdAtIso,
    this.details,
  });

  final String id;
  final String mode; // "mode1" | "mode2" | "fusion" | "mode3"
  final String title;
  final String urgency;
  final String summary;
  final String createdAtIso;
  final Map<String, dynamic>? details;

  factory SavedScanRecord.fromJson(Map<String, dynamic> json) {
    final rawDetails = json['details'];
    return SavedScanRecord(
      id: json['id']?.toString() ?? '',
      mode: json['mode']?.toString() ?? 'mode1',
      title: json['title']?.toString() ?? '',
      urgency: json['urgency']?.toString() ?? 'self_care',
      summary: json['summary']?.toString() ?? '',
      createdAtIso: json['created_at_iso']?.toString() ?? '',
      details: rawDetails is Map<String, dynamic> ? rawDetails : null,
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'mode': mode,
    'title': title,
    'urgency': urgency,
    'summary': summary,
    'created_at_iso': createdAtIso,
    if (details != null) 'details': details,
  };
}

/// Removes large base64 image payloads (such as Grad-CAM overlays) before
/// persisting scan history locally on device.
Map<String, dynamic> stripLargeImageFields(Map<String, dynamic> json) {
  dynamic clean(dynamic value) {
    if (value is Map<String, dynamic>) return stripLargeImageFields(value);
    if (value is List) return value.map(clean).toList();
    return value;
  }

  return {
    for (final entry in json.entries)
      if (entry.key != 'gradcam_overlay_png_base64')
        entry.key: clean(entry.value),
  };
}

List<String> _stringList(dynamic raw) {
  if (raw is! List) return const [];
  return raw.map((e) => e.toString()).where((s) => s.isNotEmpty).toList();
}

String prettifySnakeLabel(String raw) {
  if (raw.isEmpty) return '';
  const overrides = {
    'face_head': 'Face / Head',
    'scalp': 'Scalp',
    'trunk': 'Chest / Back / Trunk',
    'groin_folds': 'Groin / Skin Folds',
    'hands_feet': 'Hands / Feet',
    'arms_legs': 'Arms / Legs',
    'systemic_no_rash': 'Body / No Rash',
    'other': 'Other Area',
    'self_care': 'Self-Care Friendly',
    'pharmacist_or_gp': 'Pharmacist or Doctor Review',
    'urgent_care': 'Prompt Medical Care',
    'emergency_immediate': 'Immediate Emergency Care',
  };
  if (overrides.containsKey(raw)) return overrides[raw]!;
  return raw
      .split('_')
      .where((w) => w.isNotEmpty)
      .map((w) => w[0].toUpperCase() + w.substring(1))
      .join(' ');
}
