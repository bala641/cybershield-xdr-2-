# Paper Corrections

This document lists every result, figure, table, or quantitative claim in the accompanying paper that the codebase and its tests do not reproduce. Each entry references the paper section and provides a neutral "to be measured" replacement.

---

## Unsupported Quantitative Claims

### **Section 4.1 — Public-dataset accuracy figures**

**Code status:** The codebase does not include public-dataset evaluation code or ground-truth labels. The detector implementations (HostDetector, NetworkDetector) operate on live system events, but no test infrastructure exists to replay public datasets (e.g., CICIDS2017, NSL-KDD) and measure accuracy, precision, recall, or F1-score.

**Replacement:** To be measured — Run the engine against labeled public datasets with known malicious/benign samples. Compare detector outputs to ground truth and compute confusion matrix metrics (TP, TN, FP, FN, precision, recall, F1).

---

### **Section 4.2 — Confusion matrix (TP, TN, FP, FN)**

**Code status:** No confusion matrix implementation exists. The engine tracks incidents in the database (`incidents` table) but does not compare them to ground-truth labels or compute true/false positive/negative rates.

**Replacement:** To be measured — Implement ground-truth labeling infrastructure. For each detected incident, compare the detector's classification (malicious/benign) against the ground-truth label. Aggregate results into a confusion matrix and compute precision, recall, F1-score, and accuracy.

---

### **Section 4.3 — 30-run averages for detection metrics**

**Code status:** No multi-run evaluation harness exists. Tests are deterministic single-pass unit tests (108 tests in `tests/` directory). No code repeats experiments 30 times or computes average/stddev statistics across runs.

**Replacement:** To be measured — Create an evaluation harness that runs the detection pipeline 30 times with varied initial conditions (e.g., different random seeds for sampling, timing jitter). Record detection rate, latency, and resource usage for each run. Compute mean and standard deviation for each metric.

---

### **Section 5.1 — Latency figures (detection-to-response time)**

**Code status:** No latency instrumentation exists. The engine processes events in a synchronous loop (`Engine._loop()`) but does not timestamp event arrival vs. response action initiation. The `ResponseEngine.respond()` method returns immediately with `"pending_confirmation"` and does not measure end-to-end latency from detection to execution.

**Replacement:** To be measured — Add timestamps to `Incident` objects at detection time. Instrument `ResponseEngine.respond()` and `ResponseEngine.confirm_action()` to record response timestamps. Compute delta (response_time - detection_time) for each incident. Report mean, median, p95, p99 latencies across a workload.

---

### **Section 5.2 — Throughput figures (events/sec, incidents/sec)**

**Code status:** No throughput measurement exists. The engine processes events serially in `Engine._loop()` without rate tracking. No benchmark measures events-per-second or incidents-per-second under sustained load.

**Replacement:** To be measured — Create a synthetic event generator that emits events at known rates (e.g., 100, 1000, 10000 events/sec). Measure how many events the engine processes per second and how many incidents are detected per second. Identify throughput limits and bottlenecks (CPU, I/O, database writes).

---

### **Section 3.2 — 80-entry software inventory claim**

**Code status:** The example file `data/software_inventory.example.json` contains only 10 sample entries (Python, Node.js, curl, openssl, etc.). The code does not include an 80-entry inventory, nor does it scan the system to auto-generate such an inventory. The `CVEIntelligence.lookup()` method queries NVD for any provided software name, but no pre-populated 80-entry list exists.

**Replacement:** To be measured — Implement an automated software inventory scanner that enumerates installed packages (via system package managers: apt, yum, brew, choco, pip, npm, etc.). Generate a complete inventory and test CVE lookups for all entries. Report the actual count of discovered software packages.

---

### **Section 6.1 — Resource utilization (CPU%, memory MB)**

**Code status:** No resource profiling exists. The engine does not measure or report its own CPU or memory usage. The dashboard `/api/status` endpoint returns sensor health but not engine resource consumption.

**Replacement:** To be measured — Instrument the engine with `psutil` to track CPU percentage and memory usage (RSS, VMS). Log resource metrics at regular intervals (e.g., every 5 seconds). Report mean, max, and p95 resource usage under idle, light, and heavy workloads.

---

### **Section 6.2 — Comparison with other XDR systems**

**Code status:** No comparative evaluation exists. The codebase does not include side-by-side tests against commercial or open-source XDR systems (e.g., Wazuh, OSSEC, Elastic Security). No benchmark measures detection rate, latency, or resource usage relative to other systems.

**Replacement:** To be measured — Set up parallel deployments of CyberShield and baseline XDR systems. Run identical workloads (synthetic attacks, benign traffic) through both systems. Compare detection rates (TP/FP), response latencies, and resource consumption. Report relative performance deltas.

---

### **Section 7.1 — Scalability to N endpoints**

**Code status:** The current architecture is single-host only. The engine runs on the host it protects and does not support multi-host aggregation, remote sensors, or centralized management. No scalability tests exist for N>1 endpoints.

**Replacement:** To be measured — Implement a multi-host architecture (agent-server model or federated design). Deploy agents to N endpoints (N=10, 100, 1000). Measure aggregate event throughput, detection latency, and central server resource usage as N scales. Report scalability limits and bottlenecks.

---

## Notes

- **No invented numbers:** All entries above state "to be measured" and do not fabricate results.
- **Implementation priority:** Public-dataset accuracy and confusion matrix are highest priority for research validation.
- **Testing infrastructure:** Most measurements require new evaluation harnesses not present in the current codebase (e.g., multi-run scripts, profiling tools, comparative benchmarks).

---

**Last updated:** December 22, 2026
