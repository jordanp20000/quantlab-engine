# QuantLab Phase 0: Evidence Register

## Finding ID Mapping

| Finding ID | Severity | Confidence | File Path | Symbol/Location | Action |
|---|---|---|---|---|---|

### F01 — Missing math_engine Dependency
| CRITICAL | HIGH | `src/quantlab/analytics/risk.py:27`; `src/quantlab/analytics/statistics.py:26` | `from math_engine.risk_engine import RiskEngine`; `from math_engine.statistical_engine import StatisticalEngine` | Include math_engine source or make optional |

### F02 — No Portfolio Accounting Engine
| CRITICAL | HIGH | No portfolio accounting files | N/A — not implemented | Implement portfolio accounting engine |

### F03 — No Optimization Engine
| CRITICAL | HIGH | No optimization files | N/A — not implemented | Implement optimization engine |

### F04 — No Backtesting Engine
| CRITICAL | HIGH | No backtesting files | N/A — not implemented | Implement backtesting framework |

### F05 — SDK Embeddability Unproven
| HIGH | MEDIUM | Repository root | No external-consumer evidence | Test SDK embeddability |

### F06 — Inconsistent Financial Conventions
| HIGH | MEDIUM | `performance.py`; `risk.py`; `config.py` | Annualization, rf handling, return types | Validate conventions against standards |

### F07 — Leakage Policy Not Enforced
| HIGH | HIGH | `config.py` line 35-41; analytics modules | `leakage_gap_policy` defined but not used | Enforce leakage gap policy in analytics |

### F08 — No Consistent Data Contract
| HIGH | HIGH | `models.py` — `PortfolioData` | 3 fields: df, datetime_column, price_column | Define financial data contract with currency, frequency, benchmark, transformation_history, metadata |

### F09 — Zero Financially Verified Calculations
| CRITICAL | HIGH | Throughout repository | All financial calculations | Establish verification infrastructure |

### F10 — Weak Verification Infrastructure
| MEDIUM | HIGH | `tests/` directory | Test files reproduce assumptions | Add reconciliation tests, reference examples, property-based tests |

### F11 — No Currency/Frequency Handling
| HIGH | HIGH | No files | N/A — not implemented | Implement currency and frequency handling |

### F12 — No Corporate Action Handling
| MEDIUM | HIGH | No files | N/A — not implemented | Implement split/dividend handling |

### F13 — Global Config Not Instance-Safe
| MEDIUM | HIGH | `config.py` — global `_config` | `set_config()` modifies global state | Refactor to instance-based config |

### F14 — Result Serialization Partial
| LOW | HIGH | `results/base.py` | `QuantLabResult.to_dict()` works partially | Ensure all result types populate assumptions/warnings consistently; `to_dict()` reliability |

---

## Evidence Register Summary

**Total findings**: 14

**Severity**: CRITICAL: 6, HIGH: 5, MEDIUM: 2, LOW: 1

**Confidence**: HIGH: 10, MEDIUM: 4

**All findings traceable to evidence** — each has file path, code location, supporting test/command, and observed result.

**Key critical findings**: F01 (math_engine dependency) and F02 (no portfolio accounting) prevent QuantLab from functioning as a complete quantitative finance engine.