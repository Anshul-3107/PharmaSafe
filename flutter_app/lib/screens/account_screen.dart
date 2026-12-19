import 'package:material_ui/material_ui.dart';

import '../services/api_client.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import 'privacy_screen.dart';

class AccountScreen extends StatefulWidget {
  const AccountScreen({super.key, required this.onSuccess});
  final Future<void> Function(Map<String, dynamic>) onSuccess;
  @override
  State<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends State<AccountScreen> {
  final name = TextEditingController();
  final password = TextEditingController();
  bool register = false;
  bool busy = false;
  bool hidden = true;
  String? error;

  @override
  void dispose() {
    name.dispose();
    password.dispose();
    super.dispose();
  }

  Future<void> submit() async {
    if (busy) return;
    if (AppState.defaultBaseUrl.isEmpty) {
      setState(
        () => error =
            'This preview has no server configured. Sign-in is unavailable.',
      );
      return;
    }
    if (!RegExp(r'^[a-zA-Z0-9_.-]{3,40}$').hasMatch(name.text.trim())) {
      setState(
        () => error = 'Use 3 to 40 letters, numbers, dots, underscores or hyphens for your username.',
      );
      return;
    }
    if (password.text.isEmpty) {
      setState(() => error = 'Enter your password.');
      return;
    }
    setState(() {
      busy = true;
      error = null;
    });
    final client = PharmaSafeApiClient(
      baseUrl: AppState.defaultBaseUrl,
      apiKey: AppState.defaultApiKey,
    );
    try {
      final data = await client.account(
        register ? 'register' : 'login',
        username: name.text.trim(),
        password: password.text,
      );
      if (mounted) await widget.onSuccess(data);
    } on ApiException catch (e) {
      if (mounted) setState(() => error = e.message);
    } catch (_) {
      if (mounted) {
        setState(
          () => error = 'Could not open your account. Please sign in again.',
        );
      }
    } finally {
      client.dispose();
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 400),
              child: AutofillGroup(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Icon(
                          Icons.health_and_safety_rounded,
                          color: colors.primary,
                          size: 34,
                        ),
                        const SizedBox(width: 8),
                        const Expanded(
                          child: Text(
                            'PharmaSafe',
                            style: TextStyle(
                              fontSize: 22,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 36),
                    Text(
                      register ? 'Create your account' : 'Sign in',
                      style: const TextStyle(
                        fontSize: 28,
                        fontWeight: FontWeight.w700,
                        letterSpacing: -.6,
                      ),
                    ),
                    const SizedBox(height: 10),
                    Text(
                      register
                          ? 'Choose a username and a password with at least 8 characters.'
                          : 'Sign in to check symptoms, scan your skin and view your saved routines.',
                      style: TextStyle(
                        height: 1.45,
                        color: context.pharma.textMuted,
                      ),
                    ),
                    const SizedBox(height: 24),
                    TextField(
                      controller: name,
                      enabled: !busy,
                      autocorrect: false,
                      textInputAction: TextInputAction.next,
                      autofillHints: const [AutofillHints.username],
                      decoration: const InputDecoration(
                        labelText: 'Username',
                        prefixIcon: Icon(Icons.person_outline),
                      ),
                    ),
                    const SizedBox(height: 16),
                    TextField(
                      controller: password,
                      enabled: !busy,
                      obscureText: hidden,
                      autocorrect: false,
                      enableSuggestions: false,
                      autofillHints: [
                        register
                            ? AutofillHints.newPassword
                            : AutofillHints.password,
                      ],
                      onSubmitted: (_) => submit(),
                      decoration: InputDecoration(
                        labelText: 'Password',
                        prefixIcon: const Icon(Icons.lock_outline),
                        suffixIcon: IconButton(
                          tooltip: hidden ? 'Show password' : 'Hide password',
                          icon: Icon(
                            hidden
                                ? Icons.visibility_outlined
                                : Icons.visibility_off_outlined,
                          ),
                          onPressed: () => setState(() => hidden = !hidden),
                        ),
                      ),
                    ),
                    if (error != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 14),
                        child: Text(
                          error!,
                          style: TextStyle(color: colors.error),
                        ),
                      ),
                    const SizedBox(height: 22),
                    FilledButton(
                      onPressed: busy ? null : submit,
                      child: Text(
                        busy
                            ? 'Please wait…'
                            : register
                            ? 'Create account'
                            : 'Sign in',
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextButton(
                      onPressed: busy
                          ? null
                          : () => setState(() {
                              register = !register;
                              hidden = true;
                              error = null;
                              password.clear();
                            }),
                      child: Text(
                        register
                            ? 'Already registered? Sign in'
                            : 'Create account',
                      ),
                    ),
                    const PrivacyButton(),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
