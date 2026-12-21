import 'dart:typed_data';

import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../services/api_client.dart';
import '../services/private_photo.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/pharma_widgets.dart';

class AccountManagementScreen extends StatelessWidget {
  const AccountManagementScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final account = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;
    final header = cs.brightness == Brightness.dark
        ? Colors.white
        : cs.onSurface;
    void open(Widget dialog) => showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (_) => dialog,
    );
    void edit() => open(_ProfileEditor(account));
    return SectionScaffold(
      accent: context.pharma.mode2Primary,
      appBar: AppBar(
        flexibleSpace: const GlassHeader(),
        foregroundColor: header,
        title: Text('Account Management', style: TextStyle(color: header)),
      ),
      body: ListView(
        padding: sectionInsets(context, 12),
        children: [
          Card(
            child: Column(
              children: [
                const SizedBox(height: 20),
                _Avatar(account.profilePicture),
                TextButton.icon(
                  onPressed: edit,
                  icon: const Icon(Icons.edit_outlined, size: 18),
                  label: const Text('Edit profile picture'),
                ),
                const Divider(height: 1),
                ListTile(
                  title: const Text('Display name'),
                  subtitle: Text(account.displayName),
                  trailing: const Icon(Icons.edit_outlined),
                  onTap: edit,
                ),
                const Divider(height: 1),
                ListTile(
                  title: const Text('Username'),
                  subtitle: SelectableText(account.username),
                  trailing: const Icon(Icons.lock_outline, size: 18),
                ),
              ],
            ),
          ),
          const Padding(
            padding: EdgeInsets.fromLTRB(12, 8, 12, 18),
            child: Text(
              'Your display name and profile picture are saved only on this device.',
            ),
          ),
          Card(
            child: Column(
              children: [
                const ListTile(
                  leading: Icon(Icons.lock_outline),
                  title: Text('Password'),
                  subtitle: Text('••••••••', semanticsLabel: 'Hidden'),
                ),
                const Divider(height: 1),
                ListTile(
                  title: const Text('Change password'),
                  leading: const Icon(Icons.key_rounded),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => open(_PasswordEditor(account)),
                ),
              ],
            ),
          ),
          const SizedBox(height: 18),
          Card(
            child: Column(
              children: [
                ListTile(
                  textColor: cs.error,
                  iconColor: cs.error,
                  leading: const Icon(Icons.logout_rounded),
                  title: const Text('Sign out'),
                  onTap: account.logout,
                ),
                const Divider(height: 1),
                ListTile(
                  textColor: cs.error,
                  iconColor: cs.error,
                  leading: const Icon(Icons.person_remove_outlined),
                  title: const Text('Delete account'),
                  onTap: () => open(_DeleteAccount(account)),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Avatar extends StatelessWidget {
  const _Avatar(this.picture);
  final Uint8List? picture;
  @override
  Widget build(BuildContext context) => CircleAvatar(
    radius: 40,
    backgroundImage: picture == null ? null : MemoryImage(picture!),
    child: picture == null ? const Icon(Icons.person_rounded, size: 44) : null,
  );
}

class _ProfileEditor extends StatefulWidget {
  const _ProfileEditor(this.account);
  final AppState account;
  @override
  State<_ProfileEditor> createState() => _ProfileEditorState();
}

class _ProfileEditorState extends State<_ProfileEditor> {
  late final name = TextEditingController(text: widget.account.displayName);
  late Uint8List? picture = widget.account.profilePicture;
  bool busy = false;
  String? error;
  @override
  void dispose() {
    name.dispose();
    super.dispose();
  }

  Future<void> pick() async {
    if (busy) return;
    setState(() {
      busy = true;
      error = null;
    });
    try {
      final file = await ImagePicker().pickImage(
        source: ImageSource.gallery,
        maxWidth: 192,
        maxHeight: 192,
        requestFullMetadata: false,
      );
      if (file != null) {
        final bytes = await privatePhoto(file);
        if (bytes.length > 256 * 1024) throw const FormatException();
        picture = bytes;
      }
    } catch (_) {
      error = 'Could not read this picture. Choose a different photo.';
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> save() async {
    if (busy) return;
    setState(() {
      busy = true;
      error = null;
    });
    try {
      await widget.account.saveProfile(name.text, picture);
      if (mounted) Navigator.pop(context);
    } catch (_) {
      if (mounted) {
        setState(() {
          busy = false;
          error = 'Could not save your profile. Try again.';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => PopScope(
    canPop: !busy,
    child: AlertDialog(
      scrollable: true,
      title: const Text('Edit profile'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          _Avatar(picture),
          TextButton.icon(
            onPressed: busy ? null : pick,
            icon: const Icon(Icons.photo_library_outlined),
            label: const Text('Choose picture'),
          ),
          if (picture != null)
            TextButton(
              onPressed: busy ? null : () => setState(() => picture = null),
              child: const Text('Remove picture'),
            ),
          const SizedBox(height: 12),
          TextField(
            controller: name,
            enabled: !busy,
            maxLength: 50,
            textCapitalization: TextCapitalization.words,
            decoration: InputDecoration(
              labelText: 'Display name',
              hintText: widget.account.username,
              helperText: 'Leave blank to use your username.',
              helperMaxLines: 3,
            ),
          ),
          if (error != null)
            Text(
              error!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: busy ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(onPressed: busy ? null : save, child: const Text('Save')),
      ],
    ),
  );
}

class _PasswordEditor extends StatefulWidget {
  const _PasswordEditor(this.account);
  final AppState account;
  @override
  State<_PasswordEditor> createState() => _PasswordEditorState();
}

class _PasswordEditorState extends State<_PasswordEditor> {
  final fields = List.generate(3, (_) => TextEditingController());
  bool busy = false;
  String? error;
  @override
  void dispose() {
    for (final field in fields) {
      field.dispose();
    }
    super.dispose();
  }

  Future<void> submit() async {
    if (busy) return;
    final current = fields.first.text;
    final next = fields[1].text;
    if (current.isEmpty ||
        next.runes.length < 8 ||
        next == current ||
        next != fields.last.text) {
      setState(
        () => error = current.isEmpty
            ? 'Enter your current password.'
            : next.runes.length < 8
            ? 'Use at least 8 characters.'
            : next == current
            ? 'Choose a different password.'
            : 'New passwords do not match.',
      );
      return;
    }
    setState(() {
      busy = true;
      error = null;
    });
    try {
      await widget.account.changePassword(current, next);
    } on ApiException catch (e) {
      if (mounted) {
        setState(() {
          busy = false;
          error = e.message;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => PopScope(
    canPop: !busy,
    child: AlertDialog(
      scrollable: true,
      title: const Text('Change password'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Text(
            'Use at least 8 characters. After saving, sign in again with your new password.',
          ),
          for (final (index, label) in const [
            'Current password',
            'New password',
            'Confirm new password',
          ].indexed)
            Padding(
              padding: const EdgeInsets.only(top: 14),
              child: TextField(
                controller: fields[index],
                enabled: !busy,
                obscureText: true,
                autocorrect: false,
                enableSuggestions: false,
                textInputAction: index == 2
                    ? TextInputAction.done
                    : TextInputAction.next,
                decoration: InputDecoration(labelText: label),
              ),
            ),
          if (error != null)
            Text(
              error!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: busy ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: busy ? null : submit,
          child: Text(busy ? 'Saving…' : 'Save password'),
        ),
      ],
    ),
  );
}

class _DeleteAccount extends StatefulWidget {
  const _DeleteAccount(this.account);
  final AppState account;
  @override
  State<_DeleteAccount> createState() => _DeleteAccountState();
}

class _DeleteAccountState extends State<_DeleteAccount> {
  final password = TextEditingController();
  bool busy = false;
  String? error;

  @override
  void dispose() {
    password.dispose();
    super.dispose();
  }

  Future<void> remove() async {
    if (busy) return;
    if (password.text.isEmpty) {
      setState(() => error = 'Enter your current password.');
      return;
    }
    setState(() {
      error = null;
      busy = true;
    });
    try {
      final cleared = await widget.account.deleteAccount(password.text);
      if (!cleared && mounted) {
        password.clear();
        setState(
          () => error = 'Account deleted. Clear PharmaSafe storage in Android Settings to remove remaining local data.',
        );
      }
    } on ApiException catch (e) {
      if (!mounted) return;
      password.clear();
      setState(() {
        busy = false;
        error = e.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) => PopScope(
    canPop: !busy,
    child: AlertDialog(
      scrollable: true,
      title: const Text('Permanently delete account?'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            'This removes the account for ${widget.account.username}, its session, and your local profile, scans and routines on this device. Other devices and exported PDFs are unaffected. This cannot be undone.',
          ),
          const SizedBox(height: 12),
          TextField(
            controller: password,
            enabled: !busy,
            obscureText: true,
            autocorrect: false,
            enableSuggestions: false,
            decoration: const InputDecoration(labelText: 'Current password'),
          ),
          if (error != null)
            Text(
              error!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
        ],
      ),
      actions: [
        if (busy && error != null)
          TextButton(
            onPressed: widget.account.onExpired,
            child: const Text('Sign out'),
          )
        else ...[
          TextButton(
            onPressed: busy ? null : () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: busy ? null : remove,
            style: TextButton.styleFrom(
              foregroundColor: Theme.of(context).colorScheme.error,
            ),
            child: Text(busy ? 'Deleting…' : 'Delete permanently'),
          ),
        ],
      ],
    ),
  );
}
