# CyberShield XDR: CVE-Aware Extended Detection and Response

CyberShield XDR is a Windows desktop prototype that monitors network traffic and running processes, links related events, scores their risk using vulnerability data, and asks the user before taking action.

## About

Many attacks touch both the network and the host, but tools that watch only one layer show separate alerts. CyberShield XDR combines a network sensor and a host sensor, correlates events that occur within 30 seconds of each other, and scores them using CVSS, EPSS and the CISA KEV catalogue. Results are shown in a dashboard inside the app window and recorded in a SQLite audit log.

## Features

- Port-scan and flood (DDoS-like) detection from network traffic.
- Detection of listed malicious process names and sustained high CPU use (possible cryptomining).
- Correlation of network and host events into linked Critical incidents.
- Risk scoring with CVE, CVSS, EPSS and KEV data (bundled sample data in demo mode).
- Dashboard in its own app window, with timeline, event list, response log and CSV download.
- Alert window for security incidents.
- Dry-run by default: no process is killed and no IP is blocked.
- Demo mode with simulated attack scenarios.

## Requirements

- **Operating system:** Windows 10 or 11 (64-bit), run as administrator.
- **Language:** Python 3.12 (for running from source).
- **Packet capture:** [Npcap](https://npcap.com) for live network monitoring.
- **Libraries:** Scapy, psutil, Flask, requests, pywebview.
- **Database:** SQLite.
- **Packaging:** PyInstaller.
- **Display:** Microsoft Edge WebView2 Runtime.

## Installation and Usage

Run from source:

```bat
pip install -r requirements.txt pywebview
python cybershield_app.py --demo
```

Omit `--demo` for live monitoring. If you installed the packaged app, use the **CyberShield XDR** or **CyberShield Demo** desktop shortcut.

## System Architecture

```mermaid
flowchart TD
    A[Network sensor: Scapy] --> C[Correlation engine]
    B[Host sensor: psutil] --> C
    C --> D[Risk scoring]
    V[CVE, CVSS, EPSS, KEV] --> D
    D --> E[Response engine: user confirmation, dry-run]
    E --> F[(SQLite audit log)]
    F --> G[Dashboard and alert window]
```

Risk score: `R = 0.4C + 0.3(CVSS/10) + 0.2 EPSS + 0.1 KEV`, where `C` is the correlation confidence. Without CVE data, `R = C`.

## Output

### Output 1: Dashboard

<img width="1917" height="1055" alt="image" src="https://github.com/user-attachments/assets/e47939d8-807e-4ee8-af46-2f4f7035fff8" />


### Output 2: Security alert window

<img width="597" height="430" alt="image" src="https://github.com/user-attachments/assets/1ca89fa8-f68f-47b9-b0c3-21aff38952b5" />


**Detection accuracy:** not yet measured.

**Automated tests:** 120 passed, 5 skipped (macOS tests) at the last recorded full run.

## Results and Impact

The prototype shows network and host activity in one place and links related events, which can help a user understand a multi-step attack. Every response decision is logged.

**Limitations:** it detects only the attack types listed above and does not replace antivirus software. Process detection relies on names, correlation is based on time, and it has not been evaluated on public datasets.

## Team

- Saravana Kumar S
- Bala B
- Mohan Raj S

**Mentor:** Berlin Magthalin R, Saveetha Engineering College, Chennai.

## References

1. M. Khayat, E. Barka, M. A. Serhani, F. Sallabi, K. Shuaib, and H. M. Khater, "Empowering security operation center with artificial intelligence and machine learning—A systematic literature review," IEEE Access, vol. 13, pp. 19162–19197, 2025, doi: 10.1109/ACCESS.2025.3532951.
2. S. Perone et al., "ZADIG: A novel extended detection and response system," in Proc. 2024 IEEE Int. Conf. Cyber Security and Resilience (CSR), 2024, pp. 688–693, doi: 10.1109/CSR61664.2024.10679420.
3. M. A. Maliki, P. Sukarno, and A. A. Wardana, "Integration of heterogeneous IDS with SIEM for DDoS attack detection in computer networked multi-organizational environments," in Proc. 2024 5th Int. Conf. Communications, Information, Electronic and Energy Systems (CIEES), 2024, pp. 1–7, doi: 10.1109/CIEES62939.2024.10811423.
4. A. Chandran, T. K. S. Aravind, R. Y. Vignesh, G. V. Kavya, and M. K. Aman, "Real-time port scan detection and automated response framework using log-based analysis and SIEM integration," in Proc. 2026 Third Int. Conf. Networking and Communications (ICNWC), 2026, pp. 1–6, doi: 10.1109/ICNWC68145.2026.11518227.
5. A. Kapera and M. Niemiec, "Dynamic risk thresholds for SIEM alerting based on machine learning," IEEE Access, vol. 13, pp. 121034–121047, 2025, doi: 10.1109/ACCESS.2025.3588441.
6. J. Xie, S. Li, X. Yun, T. Yin, H. Xu, and P. Sun, "Traffic2Chain: Revealing covert multi-step attacks through unsupervised traffic behaviour correlation," IEEE Trans. Inf. Forensics Security, vol. 20, pp. 9289–9304, 2025, doi: 10.1109/TIFS.2025.3601396.
7. Q. Wang, W. Wang, Y. Wang, J. Ren, and B. Zhang, "Multi-stage network attack detection algorithm based on Gaussian mixture hidden Markov model and transfer learning," IEEE Trans. Autom. Sci. Eng., vol. 22, pp. 3470–3484, 2025, doi: 10.1109/TASE.2024.3395355.
8. S. U. Shaukat, S. Khan, and S. Parkinson, "A review on multi-step attack detection," IEEE Access, vol. 13, pp. 161779–161805, 2025, doi: 10.1109/ACCESS.2025.3607497.
9. Y. Habi, N. Abdelli, M.-T. Kechadi, and A. Tari, "ML driven alert correlation approaches for attack detection," in Proc. 2025 Int. Conf. Artificial Intelligence and Innovative Applications (AIIA), 2025, pp. 1–8, doi: 10.1109/AIIA68273.2025.11383661.
10. M. Venuturumilli, V. L. M. Nune, M. Praveen, H. R. Suresh, G. Elumalai, and P. Chitra, "Enhancing cybersecurity: A scalable system for real-time threat detection using ML and automated response," in Proc. 2024 Int. Conf. Innovative Computing, Intelligent Communication and Smart Electrical Systems (ICSES), 2024, pp. 1–7, doi: 10.1109/ICSES63760.2024.10910406.
11. E. Sujatha, K. Premnath, R. Kulaganachi, V. Pooja, D. Mehanthyka, and N. Suganthi, "Empowering IoT cybersecurity network attacks using machine learning," in Universal Threats in Expert Applications and Solutions (UNI-TEAS 2025), Lecture Notes in Networks and Systems, vol. 1450. Singapore: Springer, 2026, doi: 10.1007/978-981-96-7289-9_17.
12. V. G. da S. Ruffo et al., "Anomaly and intrusion detection using deep learning for software-defined networks: A survey," Expert Syst. Appl., vol. 256, Art. no. 124982, 2024, doi: 10.1016/j.eswa.2024.124982.
13. S. Fuhrman, O. Gungor, and T. Rosing, "CND-IDS: Continual novelty detection for intrusion detection systems," in Proc. 2025 62nd ACM/IEEE Design Automation Conf. (DAC), 2025, pp. 1–7, doi: 10.1109/DAC63849.2025.11132541.
14. S. S. and S. Ramakrishnan et al., "Intrusion detection system with explainable AI and recommendation system," in Proc. 2026 7th Int. Conf. Smart Systems and Inventive Technology (ICSSIT), 2026, pp. 861–870, doi: 10.1109/ICSSIT69151.2026.11656510.
15. P. Goldschmidt and D. Chudá, "Network intrusion datasets: A survey, limitations, and recommendations," Comput. Secur., vol. 156, Art. no. 104510, 2025, doi: 10.1016/j.cose.2025.104510.
16. E. H. Tan, I. E. Unal, S. Rhea, and U. Tatar, "Analysis of vulnerability severity and exploit probability scoring frameworks: CVSS and EPSS," in Proc. 2025 Systems and Information Engineering Design Symp. (SIEDS), 2025, pp. 54–59, doi: 10.1109/SIEDS65500.2025.11021216.
17. N. Shimizu and M. Hashimoto, "Vulnerability management chaining: An integrated framework for efficient cybersecurity risk prioritization," IEEE Access, vol. 14, pp. 31407–31424, 2026, doi: 10.1109/ACCESS.2026.3665768.
18. B. K. Verma and S. Verma, "A deep learning framework for software vulnerability classification using transfer learning," in Proc. 2025 Int. Conf. Networks and Cryptology (NETCRYPT), 2025, pp. 1197–1205, doi: 10.1109/NETCRYPT65877.2025.11102440.
19. Q. Zhan, X. Hu, Z. Li, X. Xia, D. Lo, and S. Li, "PS3: Precise patch presence test based on semantic symbolic signature," in Proc. 2024 IEEE/ACM 46th Int. Conf. Software Engineering (ICSE), 2024, pp. 2061–2072, doi: 10.1145/3597503.3639134.
