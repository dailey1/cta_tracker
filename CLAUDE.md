# CTA L tracker (Rust)
- crates/core: no_std + alloc. Parsing and arrival logic only; no networking,
  files, clock or std. This will run on a microcontroller.
- crates/app: std. HTTP, key loading, localhost page. Depends on core.
- Check: cargo test, cargo clippy --all-targets -- -D warnings,
  cargo build -p cta-core --target thumbv7em-none-eabihf,
  cargo build -p cta-core --target riscv32imac-unknown-none-elf (ESP32-C5)
- The API key is in api.key. Code reads it at runtime. Never open, print,
  log, hardcode or commit it. Never log full request URLs.
- The browser never receives the key. Tests use fake responses.
- Never weaken or delete tests to make them pass.
- The 'Manager' shall be referred to as the human/owner, if there is a conflicting answer or decision then the manager should be consulted, any major questions shall go through them.
- housekeeping/questions.md has two sections, OPEN QUESTIONS and CLOSED QUESTIONS. Never
  delete a question: when answered, add the answer and move it to CLOSED.
- Only the main agent (system architect) commits. Sub-agents never commit:
  they report back, and the main agent reviews, checks and commits in main.
