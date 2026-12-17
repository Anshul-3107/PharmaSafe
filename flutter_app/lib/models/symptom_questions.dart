/// These rules choose prompts only. They never infer answers from free text.
typedef SymptomQuestion = ({String title, List<String> options});

List<SymptomQuestion> symptomQuestions(String text, Set<String> selected) {
  bool matches(String pattern, List<String> ids) =>
      ids.any(selected.contains) ||
      RegExp('\\b(?:$pattern)\\b', caseSensitive: false).hasMatch(text);

  final respiratory = matches(
    'fever|feverish|cough(?:ing)?|cold|sore throat|red eyes|runny nose|sneezing',
    [
      'fever',
      'cough_cold_eyes',
      'sore_throat',
      'mouth_sores',
      'swollen_lymph_nodes',
    ],
  );
  final skin = matches(
    'rash(?:es)?|itch(?:y|ing)?|skin|spots?|patch(?:es)?|flaky|scaly|redness|blisters?|bumps?',
    [
      'itchy',
      'intense_night_itch',
      'redness',
      'raised_patch',
      'discolored_patch',
      'ring_border',
      'scaly_flaky',
      'dry_cracked',
      'thick_scaly_plaque',
      'blisters_fluid',
      'hives_welts',
      'white_patches',
      'one_sided_rash',
    ],
  );
  final wound = matches(
    'cuts?|scrapes?|wounds?|burns?|burned|burnt|bleeding|pus',
    [
      'open_wound',
      'raw_broken_skin',
      'painful_burn',
      'bleeding',
      'pus_bumps',
      'crusting_oozing',
      'spreading_redness',
    ],
  );
  return [
    if (respiratory || skin)
      (
        title: 'Have you noticed any skin changes?',
        options: ['redness', 'discolored_patch', 'blisters_fluid', 'itchy'],
      ),
    if (skin)
      (
        title: 'What does the affected skin look or feel like?',
        options: [
          'ring_border',
          'raised_patch',
          'scaly_flaky',
          'dry_cracked',
          'thick_scaly_plaque',
          'intense_night_itch',
        ],
      ),
    if (wound)
      (
        title: 'What do you notice around the area?',
        options: [
          'swelling',
          'spreading_redness',
          'crusting_oozing',
          'bleeding',
        ],
      ),
    if (skin || respiratory)
      (
        title: 'What other symptoms have you noticed?',
        options: [
          'fever',
          'cough_cold_eyes',
          'sore_throat',
          'mouth_sores',
          'swollen_lymph_nodes',
        ],
      ),
    if (!skin &&
        !respiratory &&
        !wound &&
        matches(
          'headaches?|migraine|nausea|nauseous|stomach|vomiting|body aches',
          ['headache_pain', 'stomach_nausea', 'joint_muscle_pain'],
        ))
      (
        title: 'Have you noticed any of these together?',
        options: [
          'headache_pain',
          'stomach_nausea',
          'joint_muscle_pain',
          'fever',
        ],
      ),
  ];
}
