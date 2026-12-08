import 'package:flutter/material.dart';

void main() => runApp(const SlackEvidenceExporterApp());

class SlackEvidenceExporterApp extends StatelessWidget {
  const SlackEvidenceExporterApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'Slack Evidence Exporter',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1769AA), brightness: Brightness.dark), useMaterial3: true),
        home: const CaptureHomePage(),
      );
}

class CaptureHomePage extends StatelessWidget {
  const CaptureHomePage({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Slack Evidence Exporter')),
        body: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 720),
            child: ListView(padding: const EdgeInsets.all(24), children: [
              const Icon(Icons.fact_check_outlined, size: 72, color: Color(0xFF63B3FF)),
              const SizedBox(height: 20),
              Text('Capture and preserve Slack evidence', style: Theme.of(context).textTheme.headlineSmall, textAlign: TextAlign.center),
              const SizedBox(height: 12),
              const Text('A cross-platform workspace for manually initiated capture, local evidence storage, review and export.', textAlign: TextAlign.center),
              const SizedBox(height: 28),
              Card(child: ListTile(leading: const Icon(Icons.phone_android), title: const Text('Android capture'), subtitle: const Text('Accessibility-based capture and persistent notification action. Native integration is being implemented.'))),
              Card(child: ListTile(leading: const Icon(Icons.desktop_windows), title: const Text('Desktop capture'), subtitle: const Text('Authenticated browser capture, transcript export and integrity hashes.'))),
              Card(child: ListTile(leading: const Icon(Icons.folder_outlined), title: const Text('Evidence archive'), subtitle: const Text('Local records, review workflow and export formats.'))),
              const SizedBox(height: 18),
              const Text('Prototype note: this shared Flutter interface is the multiplatform foundation. Capture engines and OS-specific permissions must be integrated and tested per platform.', style: TextStyle(color: Colors.amber)),
            ]),
          ),
        ),
      );
}
