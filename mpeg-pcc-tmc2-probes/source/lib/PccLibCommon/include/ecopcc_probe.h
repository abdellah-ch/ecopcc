/*
 * ecopcc_probe.h - stage markers for energy profiling of TMC13 / TMC2.
 *
 * Header-only C++11. Writes "B <name> <ns>" / "E <name> <ns>" lines
 * (CLOCK_MONOTONIC) to the file named by the environment variable
 * ECOPCC_PROBE_FILE. If the variable is unset, every probe is a no-op.
 *
 * Usage inside the codec:
 *     #include "ecopcc_probe.h"
 *     {
 *       ECOPCC_STAGE("enc.geometry");     // RAII: B at construction, E at scope exit
 *       ... geometry coding ...
 *     }
 *
 * The energy is NOT read inside the codec: the EcoPCC-Bench orchestrator
 * samples the energy counter continuously and integrates it between the
 * markers. This keeps the patch minimal and identical for both codecs.
 *
 * Thread safety: markers are written under a mutex. Stage names must not
 * contain spaces. Nested stages are allowed (inner time is also counted in
 * the outer stage; the analysis reports the nesting depth).
 */
#ifndef ECOPCC_PROBE_H
#define ECOPCC_PROBE_H

#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <mutex>

namespace ecopcc {

inline std::FILE* probe_file() {
  static std::FILE* f = [] () -> std::FILE* {
    const char* p = std::getenv("ECOPCC_PROBE_FILE");
    if (!p || !*p) return nullptr;
    std::FILE* fh = std::fopen(p, "a");
    if (fh) std::setvbuf(fh, nullptr, _IOLBF, 0);
    return fh;
  }();
  return f;
}

inline void probe_mark(char kind, const char* name) {
  std::FILE* f = probe_file();
  if (!f) return;
  static std::mutex m;
  timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  long long ns = (long long)ts.tv_sec * 1000000000LL + ts.tv_nsec;
  std::lock_guard<std::mutex> lock(m);
  std::fprintf(f, "%c %s %lld\n", kind, name, ns);
  std::fflush(f);
}

struct StageScope {
  const char* name;
  explicit StageScope(const char* n) : name(n) { probe_mark('B', name); }
  ~StageScope() { probe_mark('E', name); }
  StageScope(const StageScope&) = delete;
  StageScope& operator=(const StageScope&) = delete;
};

}  // namespace ecopcc

#define ECOPCC_CAT2(a, b) a##b
#define ECOPCC_CAT(a, b) ECOPCC_CAT2(a, b)
#define ECOPCC_STAGE(name) ::ecopcc::StageScope ECOPCC_CAT(_ecopcc_stage_, __LINE__)(name)
#define ECOPCC_BEGIN(name) ::ecopcc::probe_mark('B', name)
#define ECOPCC_END(name) ::ecopcc::probe_mark('E', name)

#endif  // ECOPCC_PROBE_H
