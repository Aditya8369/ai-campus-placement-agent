import csv
import io
from typing import Any, Dict, List, Optional, Tuple

CAMPUS_CTC_PRESETS: Tuple[Dict[str, Any], ...] = (
    {
        "label": "Service / Analyst (8.0 LPA)",
        "ctc_lpa": 8.0,
        "basic_pct": 40.0,
        "hra_pct_of_basic": 40.0,
        "variable_bonus_pct": 10.0,
        "joining_bonus_lpa": 0.0,
        "cap_pf_at_statutory": True,
    },
    {
        "label": "Product Mid-Tier (14.5 LPA)",
        "ctc_lpa": 14.5,
        "basic_pct": 45.0,
        "hra_pct_of_basic": 50.0,
        "variable_bonus_pct": 10.0,
        "joining_bonus_lpa": 1.0,
        "cap_pf_at_statutory": True,
    },
    {
        "label": "High-Growth Unicorn (24.0 LPA)",
        "ctc_lpa": 24.0,
        "basic_pct": 50.0,
        "hra_pct_of_basic": 50.0,
        "variable_bonus_pct": 12.0,
        "joining_bonus_lpa": 2.0,
        "cap_pf_at_statutory": False,
    },
    {
        "label": "Big-Tech SDE-1 (42.0 LPA)",
        "ctc_lpa": 42.0,
        "basic_pct": 50.0,
        "hra_pct_of_basic": 50.0,
        "variable_bonus_pct": 15.0,
        "joining_bonus_lpa": 4.0,
        "cap_pf_at_statutory": False,
    },
)

# New Tax Regime progressive slabs (FY 2025-26 / AY 2026-27 onwards)
NEW_REGIME_SLABS: Tuple[Tuple[float, float, float], ...] = (
    (0.0, 400_000.0, 0.00),
    (400_000.0, 800_000.0, 0.05),
    (800_000.0, 1_200_000.0, 0.10),
    (1_200_000.0, 1_600_000.0, 0.15),
    (1_600_000.0, 2_000_000.0, 0.20),
    (2_000_000.0, 2_400_000.0, 0.25),
    (2_400_000.0, float("inf"), 0.30),
)

NEW_REGIME_STANDARD_DEDUCTION = 75_000.0
SECTION_87A_TAXABLE_LIMIT = 1_200_000.0
SECTION_87A_MAX_REBATE = 60_000.0
HEALTH_EDUCATION_CESS_RATE = 0.04


class CtcBreakdownError(Exception):
    """Raised when CTC breakdown input parameters fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_float(
    raw: Any,
    label: str,
    low: float,
    high: float,
    default: Optional[float] = None,
) -> float:
    if raw is None or str(raw).strip() == "":
        if default is not None:
            return float(default)
        raise CtcBreakdownError(f"'{label}' is required.")
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise CtcBreakdownError(f"'{label}' must be a valid number.") from exc
    if not (low <= val <= high):
        raise CtcBreakdownError(f"'{label}' must be between {low} and {high}.")
    return val


def _parse_bool(raw: Any, default: bool = True) -> bool:
    if raw is None:
        return default
    if isinstance(raw, bool):
        return raw
    text = str(raw).strip().lower()
    if text in ("true", "1", "yes", "on"):
        return True
    if text in ("false", "0", "no", "off"):
        return False
    return default


def compute_new_regime_income_tax(annual_taxable_income: float) -> Dict[str, Any]:
    """
    Computes annual income tax under India's New Tax Regime progressive slabs,
    including Section 87A resident rebate (up to ₹12L taxable income with
    marginal relief) and 4% Health & Education Cess.
    """
    taxable = max(0.0, float(annual_taxable_income))
    slab_rows: List[Dict[str, Any]] = []
    gross_slab_tax = 0.0

    for lower, upper, rate in NEW_REGIME_SLABS:
        if taxable <= lower:
            taxed_amount = 0.0
        elif upper == float("inf"):
            taxed_amount = taxable - lower
        else:
            taxed_amount = min(taxable, upper) - lower

        from utils.formatters import format_inr

        slab_tax = taxed_amount * rate
        gross_slab_tax += slab_tax
        upper_label = "Above ₹24,00,000" if upper == float("inf") else format_inr(int(upper), symbol=True)
        slab_rows.append(
            {
                "slab_label": f"{format_inr(int(lower), symbol=True)} – {upper_label}",
                "rate_pct": round(rate * 100.0, 1),
                "taxable_in_slab": round(taxed_amount, 2),
                "tax_amount": round(slab_tax, 2),
            }
        )

    rebate_87a = 0.0
    if taxable <= SECTION_87A_TAXABLE_LIMIT:
        rebate_87a = min(gross_slab_tax, SECTION_87A_MAX_REBATE)

    tax_after_rebate = max(0.0, gross_slab_tax - rebate_87a)

    # Marginal relief immediately above ₹12,00,000 taxable threshold
    marginal_relief = 0.0
    if taxable > SECTION_87A_TAXABLE_LIMIT:
        excess_over_limit = taxable - SECTION_87A_TAXABLE_LIMIT
        if tax_after_rebate > excess_over_limit:
            marginal_relief = tax_after_rebate - excess_over_limit
            tax_after_rebate = excess_over_limit

    cess = tax_after_rebate * HEALTH_EDUCATION_CESS_RATE
    total_annual_tax = tax_after_rebate + cess

    return {
        "taxable_income_annual": round(taxable, 2),
        "gross_slab_tax_annual": round(gross_slab_tax, 2),
        "rebate_87a_annual": round(rebate_87a, 2),
        "marginal_relief_annual": round(marginal_relief, 2),
        "cess_annual": round(cess, 2),
        "total_tax_annual": round(total_annual_tax, 2),
        "total_tax_monthly": round(total_annual_tax / 12.0, 2),
        "slabs": slab_rows,
    }


def calculate_indian_ctc_breakdown(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Breaks down an Indian campus CTC package (in LPA) into annual and monthly
    earnings, employer retiral deductions (EPF + Gratuity), variable/one-time
    exclusions, employee EPF, Professional Tax, New Tax Regime TDS, and net
    monthly take-home pay, plus RFC 4180 CSV export.
    """
    if not isinstance(payload, dict):
        raise CtcBreakdownError("Invalid request payload.")

    ctc_lpa = _parse_float(payload.get("ctc_lpa"), "ctc_lpa", 1.0, 500.0)
    basic_pct = _parse_float(payload.get("basic_pct"), "basic_pct", 25.0, 75.0, default=45.0)
    hra_pct_of_basic = _parse_float(
        payload.get("hra_pct_of_basic"), "hra_pct_of_basic", 0.0, 60.0, default=50.0
    )
    variable_bonus_pct = _parse_float(
        payload.get("variable_bonus_pct"), "variable_bonus_pct", 0.0, 50.0, default=10.0
    )
    joining_bonus_lpa = _parse_float(
        payload.get("joining_bonus_lpa"), "joining_bonus_lpa", 0.0, 100.0, default=0.0
    )
    monthly_prof_tax = _parse_float(
        payload.get("monthly_prof_tax"), "monthly_prof_tax", 0.0, 500.0, default=200.0
    )
    cap_pf_at_statutory = _parse_bool(payload.get("cap_pf_at_statutory"), default=True)

    total_ctc_annual = ctc_lpa * 100_000.0
    joining_bonus_annual = joining_bonus_lpa * 100_000.0
    if joining_bonus_annual >= total_ctc_annual * 0.6:
        raise CtcBreakdownError(
            "One-time joining bonus / Year-1 ESOP cannot exceed 60% of total CTC."
        )

    variable_bonus_annual = total_ctc_annual * (variable_bonus_pct / 100.0)
    fixed_ctc_annual = max(0.0, total_ctc_annual - variable_bonus_annual - joining_bonus_annual)

    # Core salary structure anchored on Basic % of Fixed CTC
    basic_annual = fixed_ctc_annual * (basic_pct / 100.0)
    hra_annual = basic_annual * (hra_pct_of_basic / 100.0)

    # Statutory retiral components embedded inside Fixed CTC
    # Gratuity = 4.81% of Basic (15/26 days per year of service)
    gratuity_annual = basic_annual * 0.0481

    # Employer EPF = 12% of Basic (either capped at ₹1,800/mo on ₹15k wage ceiling or 12% full Basic)
    if cap_pf_at_statutory:
        employer_pf_monthly = min(1_800.0, (basic_annual / 12.0) * 0.12)
    else:
        employer_pf_monthly = (basic_annual / 12.0) * 0.12
    employer_pf_annual = employer_pf_monthly * 12.0

    # Ensure Special Allowance stays >= 0 if high Basic/HRA percentages exceed Fixed CTC
    non_special_sum = basic_annual + hra_annual + employer_pf_annual + gratuity_annual
    if non_special_sum > fixed_ctc_annual:
        excess = non_special_sum - fixed_ctc_annual
        hra_annual = max(0.0, hra_annual - excess)
        special_allowance_annual = 0.0
    else:
        special_allowance_annual = fixed_ctc_annual - non_special_sum

    gross_fixed_cash_annual = basic_annual + hra_annual + special_allowance_annual
    gross_fixed_cash_monthly = gross_fixed_cash_annual / 12.0

    # Employee deductions from monthly gross cash
    employee_pf_monthly = employer_pf_monthly
    employee_pf_annual = employee_pf_monthly * 12.0
    prof_tax_annual = monthly_prof_tax * 12.0

    # Taxable salary under New Tax Regime (Standard Deduction ₹75,000 + Employer NPS/PF exempt)
    # Note: Tax computed on recurring fixed gross cash; variable payout TDS shown separately
    taxable_fixed_annual = max(0.0, gross_fixed_cash_annual - NEW_REGIME_STANDARD_DEDUCTION)
    tax_report = compute_new_regime_income_tax(taxable_fixed_annual)

    monthly_tds = tax_report["total_tax_monthly"]
    total_monthly_deductions = employee_pf_monthly + monthly_prof_tax + monthly_tds
    monthly_in_hand = max(0.0, gross_fixed_cash_monthly - total_monthly_deductions)
    annual_fixed_in_hand = monthly_in_hand * 12.0

    in_hand_to_ctc_ratio_pct = round((annual_fixed_in_hand / total_ctc_annual) * 100.0, 1)

    line_items: List[Dict[str, Any]] = [
        {
            "component": "Basic Salary",
            "category": "Fixed Earning",
            "annual_inr": round(basic_annual, 2),
            "monthly_inr": round(basic_annual / 12.0, 2),
        },
        {
            "component": "House Rent Allowance (HRA)",
            "category": "Fixed Earning",
            "annual_inr": round(hra_annual, 2),
            "monthly_inr": round(hra_annual / 12.0, 2),
        },
        {
            "component": "Special / Flexible Allowance",
            "category": "Fixed Earning",
            "annual_inr": round(special_allowance_annual, 2),
            "monthly_inr": round(special_allowance_annual / 12.0, 2),
        },
        {
            "component": "Gross Fixed Monthly Cash (A)",
            "category": "Subtotal",
            "annual_inr": round(gross_fixed_cash_annual, 2),
            "monthly_inr": round(gross_fixed_cash_monthly, 2),
        },
        {
            "component": "Employer EPF Contribution (Part of CTC)",
            "category": "CTC Retiral",
            "annual_inr": round(employer_pf_annual, 2),
            "monthly_inr": round(employer_pf_monthly, 2),
        },
        {
            "component": "Gratuity Provision (4.81% of Basic)",
            "category": "CTC Retiral",
            "annual_inr": round(gratuity_annual, 2),
            "monthly_inr": round(gratuity_annual / 12.0, 2),
        },
        {
            "component": "Performance Variable Bonus (Annual)",
            "category": "Variable / Non-Monthly",
            "annual_inr": round(variable_bonus_annual, 2),
            "monthly_inr": 0.0,
        },
        {
            "component": "Joining Bonus / Year-1 ESOP",
            "category": "One-Time / Non-Monthly",
            "annual_inr": round(joining_bonus_annual, 2),
            "monthly_inr": 0.0,
        },
        {
            "component": "Employee EPF Deduction (12%)",
            "category": "Monthly Deduction",
            "annual_inr": round(employee_pf_annual, 2),
            "monthly_inr": round(employee_pf_monthly, 2),
        },
        {
            "component": "Professional Tax (State PT)",
            "category": "Monthly Deduction",
            "annual_inr": round(prof_tax_annual, 2),
            "monthly_inr": round(monthly_prof_tax, 2),
        },
        {
            "component": "Income Tax TDS + 4% Cess (New Regime)",
            "category": "Monthly Deduction",
            "annual_inr": round(tax_report["total_tax_annual"], 2),
            "monthly_inr": round(monthly_tds, 2),
        },
        {
            "component": "Net Monthly In-Hand Salary (Take-Home)",
            "category": "Net Take-Home",
            "annual_inr": round(annual_fixed_in_hand, 2),
            "monthly_inr": round(monthly_in_hand, 2),
        },
    ]

    csv_buf = io.StringIO()
    writer = csv.writer(csv_buf, lineterminator="\r\n")
    writer.writerow(["Component", "Category", "Annual_INR", "Monthly_INR"])
    for item in line_items:
        writer.writerow(
            [
                item["component"],
                item["category"],
                f"{item['annual_inr']:.2f}",
                f"{item['monthly_inr']:.2f}",
            ]
        )

    if clean_fmt == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Disclaimer", disclaimer])
        writer.writerow(["Financial Year", breakdown["financial_year"]])
        writer.writerow(["Company", company, "Headline CTC (INR)", s["total_ctc_inr"]])
        writer.writerow([])
        writer.writerow(["Component", "Category", "Annual_INR", "Monthly_INR"])
        for item in breakdown["line_items"]:
            writer.writerow(
                [item["component"], item["category"], item["annual_inr"], item["monthly_inr"]]
            )
        writer.writerow([])
        writer.writerow(["Summary Metric", "Amount_INR"])
        writer.writerow(["Fixed Annual Gross", s["fixed_annual_gross_inr"]])
        writer.writerow(["Employer PF (Annual)", s["employer_pf_annual_inr"]])
        writer.writerow(["Statutory Gratuity (Annual)", s["gratuity_annual_inr"]])
        writer.writerow(["Variable Bonus (Annual)", s["variable_bonus_annual_inr"]])
        writer.writerow(["Standard Deduction (Annual)", s["standard_deduction_inr"]])
        writer.writerow(["Estimated Monthly Pre-Tax Fixed", s["monthly_pre_tax_fixed_inr"]])
        writer.writerow(["Estimated Monthly Post-Deduction In-Hand", s["monthly_post_deduction_in_hand_inr"]])

        return (
            output.getvalue(),
            "text/csv; charset=utf-8",
            "ctc_salary_breakdown.csv",
        )

    raise CTCCalculatorError("Export format must be either 'markdown' or 'csv'.")
