"""
SwasthyaConnect — Clinical Risk Flagging Engine
=================================================
Analyzes vitals collected by ASHA workers during door-to-door surveys.
Returns risk level (Normal / Warning / Critical) and a list of flagged parameters
with clinical explanations.

Includes pregnancy-specific stricter thresholds for pre-eclampsia and
gestational complications.
"""


# ── Normal Ranges ────────────────────────────────────────────────────────────

THRESHOLDS = {
    'temperature': {
        'unit': '°C',
        'normal': (36.1, 37.2),
        'warning': (37.3, 38.5),
        'critical_high': 38.5,
        'critical_low': 35.5,
        'label': 'Body Temperature',
    },
    'bp_sys': {
        'unit': 'mmHg',
        'normal': (90, 120),
        'warning': (121, 139),
        'critical_high': 140,
        'critical_low': 90,
        'label': 'Systolic Blood Pressure',
    },
    'bp_dia': {
        'unit': 'mmHg',
        'normal': (60, 80),
        'warning': (81, 89),
        'critical_high': 90,
        'critical_low': 60,
        'label': 'Diastolic Blood Pressure',
    },
    'heart_rate': {
        'unit': 'bpm',
        'normal': (60, 100),
        'warning': (101, 120),
        'critical_high': 120,
        'critical_low': 50,
        'label': 'Heart Rate',
    },
    'spo2': {
        'unit': '%',
        'normal': (95, 100),
        'warning': (90, 94),
        'critical_low': 90,
        'label': 'Oxygen Saturation (SpO2)',
    },
    'hemoglobin': {
        'unit': 'g/dL',
        'normal': (12.0, 16.0),
        'warning': (10.0, 11.9),
        'critical_low': 10.0,
        'label': 'Hemoglobin',
    },
    'blood_sugar': {
        'unit': 'mg/dL',
        'normal': (70, 140),
        'warning': (141, 200),
        'critical_high': 200,
        'critical_low': 70,
        'label': 'Blood Sugar (Random)',
    },
}

# ── Pregnancy-specific stricter thresholds ──────────────────────────────────

PREGNANCY_OVERRIDES = {
    'bp_sys': {
        'warning': (121, 129),
        'critical_high': 130,  # Pre-eclampsia risk threshold
        'critical_note': '⚠️ Pre-eclampsia risk: Systolic BP ≥130 in pregnancy requires immediate medical evaluation',
    },
    'bp_dia': {
        'warning': (81, 84),
        'critical_high': 85,
        'critical_note': '⚠️ Pre-eclampsia risk: Diastolic BP ≥85 in pregnancy is a clinical emergency indicator',
    },
    'hemoglobin': {
        'warning': (10.0, 10.9),
        'critical_low': 11.0,
        'critical_note': '⚠️ Gestational anemia: Hemoglobin <11 g/dL in pregnancy needs iron supplementation & monitoring',
    },
    'heart_rate': {
        'warning': (101, 110),
        'critical_high': 110,
        'critical_note': '⚠️ Tachycardia in pregnancy: Heart rate >110 bpm may indicate complications',
    },
}


def analyze_vitals(data):
    """
    Analyzes vital signs collected during an ASHA health survey.

    Args:
        data (dict): Keys may include: temperature, bp_sys, bp_dia, heart_rate,
                     spo2, hemoglobin, blood_sugar, is_pregnant (bool), pregnancy_weeks (int)

    Returns:
        tuple: (risk_level: str, risk_flags: list[dict])
            risk_level: 'Normal', 'Warning', or 'Critical'
            risk_flags: list of {parameter, value, unit, level, explanation}
    """
    risk_flags = []
    is_pregnant = bool(data.get('is_pregnant', False))
    pregnancy_weeks = data.get('pregnancy_weeks')
    overall_level = 'Normal'

    for param_key, thresholds in THRESHOLDS.items():
        value = data.get(param_key)
        if value is None:
            continue

        try:
            value = float(value)
        except (ValueError, TypeError):
            continue

        # Apply pregnancy overrides if applicable
        effective_thresholds = thresholds.copy()
        preg_note = None
        if is_pregnant and param_key in PREGNANCY_OVERRIDES:
            override = PREGNANCY_OVERRIDES[param_key]
            effective_thresholds.update(override)
            preg_note = override.get('critical_note', '')

        label = thresholds['label']
        unit = thresholds['unit']
        level = 'Normal'
        explanation = ''

        normal_range = effective_thresholds.get('normal', (None, None))
        warning_range = effective_thresholds.get('warning', (None, None))
        critical_high = effective_thresholds.get('critical_high')
        critical_low = effective_thresholds.get('critical_low')

        # Check Critical first (most severe)
        if critical_high is not None and value > critical_high:
            level = 'Critical'
            explanation = f'{label} is dangerously HIGH at {value} {unit} (critical threshold: >{critical_high} {unit})'
            if preg_note:
                explanation = preg_note
        elif critical_low is not None and value < critical_low:
            level = 'Critical'
            explanation = f'{label} is dangerously LOW at {value} {unit} (critical threshold: <{critical_low} {unit})'
            if preg_note and 'low' in preg_note.lower():
                explanation = preg_note
        # Check Warning
        elif warning_range[0] is not None and warning_range[0] <= value <= warning_range[1]:
            level = 'Warning'
            explanation = f'{label} is elevated at {value} {unit} (warning range: {warning_range[0]}–{warning_range[1]} {unit})'
        # Check if below normal low (for params like SpO2, hemoglobin where low is bad)
        elif param_key == 'spo2' and value < normal_range[0]:
            if value < critical_low:
                level = 'Critical'
                explanation = f'SpO2 critically low at {value}% — patient may need supplemental oxygen'
            else:
                level = 'Warning'
                explanation = f'SpO2 below normal at {value}% (normal: ≥95%)'
        elif normal_range[0] is not None and value < normal_range[0]:
            # Below normal range but not caught above
            if level == 'Normal':
                level = 'Warning'
                explanation = f'{label} is below normal at {value} {unit} (normal range: {normal_range[0]}–{normal_range[1]} {unit})'

        if level != 'Normal':
            risk_flags.append({
                'parameter': label,
                'value': value,
                'unit': unit,
                'level': level,
                'explanation': explanation,
                'is_pregnancy_related': is_pregnant and param_key in PREGNANCY_OVERRIDES,
            })
            # Escalate overall level
            if level == 'Critical':
                overall_level = 'Critical'
            elif level == 'Warning' and overall_level != 'Critical':
                overall_level = 'Warning'

    # Add pregnancy context to summary
    if is_pregnant and pregnancy_weeks:
        for flag in risk_flags:
            if flag.get('is_pregnancy_related'):
                flag['explanation'] += f' (Pregnancy: {pregnancy_weeks} weeks)'

    return overall_level, risk_flags


def get_risk_color(level):
    """Returns hex color for a risk level."""
    return {
        'Normal': '#059669',
        'Warning': '#d97706',
        'Critical': '#dc2626',
    }.get(level, '#64748b')


def get_risk_emoji(level):
    """Returns emoji for a risk level."""
    return {
        'Normal': '✅',
        'Warning': '⚠️',
        'Critical': '🚨',
    }.get(level, '➖')
