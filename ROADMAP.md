# Roadmap

Done
- [x] Hebrew call transcription with a local Whisper model
- [x] Drive-triggered Grok Bot routines for recordings and SMS backups
- [x] OTP masking (English and Hebrew phrasings) with tests
- [x] Guarded outbound-call wrapper (`--confirm`, `--dry-run`)
- [x] Shared Google Doc log between two personal assistants (append-only, chat approval)

Next
- [ ] Add a calls-log digest (call history XML) next to the SMS digest
- [ ] More Hebrew sample messages: banks, couriers, kindergarten and school apps
- [x] A tiny eval set: synthetic SMS bodies labeled "needs action / ignore" (see eval/; a smoke baseline, not yet a cross-model benchmark)
- [ ] Optional on-device Whisper size choice for low-RAM machines
- [ ] Simulated-call transcript examples for Hebrew Grok Voice quality notes

Ideas welcome via issues.
