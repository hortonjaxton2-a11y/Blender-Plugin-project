"""Parameterized HC2 specifications (T1-T6) under G_atomic and G_domain grammars for Servois2 synth."""
import json

PREAMBLE = '(define-fun rzero () Real 0.0)'
REAL_EQ = [dict(name='=', type=['Real', 'Real'])]


def both(parts):
    return '(and ' + ' '.join(parts) + ')' if parts else 'true'


def either(parts):
    return '(or ' + ' '.join(parts) + ')' if parts else 'false'


def state_eq(variables):
    return dict(definition=both([f'(= {n}_1 {n}_2)' for n, _ in variables]))


def unchanged(variables, overrides):
    return [f'(= {n}_new {overrides.get(n, n)})' for n, _ in variables]


def build_t1(grammar):
    variables = [('xa', 'Real'), ('da', 'Int'), ('seenp', 'Bool'), ('latchp', 'Real'),
                 ('seenq', 'Bool'), ('latchq', 'Real'), ('bad', 'Bool')]
    terms_p = ['rzero', 'xa', '$1']
    terms_q = ['rzero', 'xa', '$1']
    p_valid = both(['(= da 0)', '(=> seenq (= $1 latchq))'])
    q_valid = both(['(= da 0)', '(=> seenp (= $1 latchp))'])
    bad_p = f'(or bad (not {p_valid}))'
    bad_q = f'(or bad (not {q_valid}))'
    methods = [
        dict(name='rawp', args=[dict(name='vp', type='Real')], **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, dict(xa='$1', seenp='true', latchp='$1', bad=bad_p))
                          + [f'(= ok (not {bad_p}))']),
             terms=dict(Real=terms_p)),
        dict(name='rawq', args=[dict(name='vq', type='Real')], **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, dict(xa='$1', seenq='true', latchq='$1', bad=bad_q))
                          + [f'(= ok (not {bad_q}))']),
             terms=dict(Real=terms_q)),
    ]
    return dict(
        task='T1_raw_vs_raw',
        grammar=grammar,
        m1='rawp',
        m2='rawq',
        spec=dict(
            name=f't1_{grammar}',
            preamble=PREAMBLE,
            state=[dict(name=n, type=t) for n, t in variables],
            states_equal=state_eq(variables),
            precondition='(and (= da 0) (not seenp) (not seenq) (not bad))',
            methods=methods,
            predicates=REAL_EQ,
        ),
    )


def build_t2(grammar):
    variables = [('xa', 'Real'), ('xb', 'Real'), ('isbound', 'Bool'), ('curw', 'Real'), ('curb', 'Real'),
                 ('seenp', 'Bool'), ('latchwp', 'Real'), ('latchbp', 'Real'),
                 ('seenq', 'Bool'), ('latchwq', 'Real'), ('latchbq', 'Real'), ('bad', 'Bool')]
    terms_p = ['rzero', 'xb', '$1', '$2'] if grammar == 'G_atomic' else ['rzero', 'xb', '$1', '$2', '(+ (* $1 xb) $2)']
    terms_q = ['rzero', 'xb', '$1', '$2'] if grammar == 'G_atomic' else ['rzero', 'xb', '$1', '$2', '(+ (* $1 xb) $2)']
    xa_new = '(+ (* $1 xb) $2)'
    p_valid = '(=> seenq (and (= $1 latchwq) (= $2 latchbq)))'
    q_valid = '(=> seenp (and (= $1 latchwp) (= $2 latchbp)))'
    bad_p = f'(or bad (not {p_valid}))'
    bad_q = f'(or bad (not {q_valid}))'
    methods = [
        dict(name='bindp', args=[dict(name='wp', type='Real'), dict(name='bp', type='Real')],
             **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, dict(isbound='true', curw='$1', curb='$2', xa=xa_new,
                                                    seenp='true', latchwp='$1', latchbp='$2', bad=bad_p))
                          + [f'(= ok (not {bad_p}))']),
             terms=dict(Real=terms_p)),
        dict(name='bindq', args=[dict(name='wq', type='Real'), dict(name='bq', type='Real')],
             **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, dict(isbound='true', curw='$1', curb='$2', xa=xa_new,
                                                    seenq='true', latchwq='$1', latchbq='$2', bad=bad_q))
                          + [f'(= ok (not {bad_q}))']),
             terms=dict(Real=terms_q)),
    ]
    return dict(
        task='T2_bind_vs_bind',
        grammar=grammar,
        m1='bindp',
        m2='bindq',
        spec=dict(
            name=f't2_{grammar}',
            preamble=PREAMBLE,
            state=[dict(name=n, type=t) for n, t in variables],
            states_equal=state_eq(variables),
            precondition='(and (not isbound) (not seenp) (not seenq) (not bad))',
            methods=methods,
            predicates=REAL_EQ,
        ),
    )


def build_t3(grammar):
    variables = [('xa', 'Real'), ('xb', 'Real'), ('da', 'Int'),
                 ('seenp', 'Bool'), ('latchp', 'Real'),
                 ('seenq', 'Bool'), ('latchwq', 'Real'), ('latchbq', 'Real'), ('bad', 'Bool')]
    terms_p = ['rzero', 'xb', '$1']
    terms_q = ['$1', '$2'] if grammar == 'G_atomic' else ['$1', '$2', '(+ (* $1 xb) $2)']
    p_valid = '(= da 0)'
    bad_p = f'(or bad (not {p_valid}))'
    xa_bind = '(+ (* $1 xb) $2)'
    q_valid = f'(=> (and (= da 0) seenp) (= {xa_bind} latchp))'
    bad_q = f'(or bad (not {q_valid}))'
    methods = [
        dict(name='rawp', args=[dict(name='vp', type='Real')], **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, dict(xa='$1', seenp='true', latchp='$1', bad=bad_p))
                          + [f'(= ok (not {bad_p}))']),
             terms=dict(Real=terms_p)),
        dict(name='bindq', args=[dict(name='wq', type='Real'), dict(name='bq', type='Real')],
             **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, dict(da='1', xa=xa_bind, seenq='true', latchwq='$1', latchbq='$2', bad=bad_q))
                          + [f'(= ok (not {bad_q}))']),
             terms=dict(Real=terms_q)),
    ]
    return dict(
        task='T3_raw_vs_bind_unordered',
        grammar=grammar,
        m1='rawp',
        m2='bindq',
        spec=dict(
            name=f't3_{grammar}',
            preamble=PREAMBLE,
            state=[dict(name=n, type=t) for n, t in variables],
            states_equal=state_eq(variables),
            precondition='(and (= da 0) (not seenp) (not seenq) (not bad))',
            methods=methods,
            predicates=REAL_EQ,
        ),
    )


def build_t4(grammar):
    variables = [('xa', 'Real'), ('xb', 'Real'), ('da', 'Int'),
                 ('seenp', 'Bool'), ('latchp', 'Real'), ('seenq', 'Bool'), ('bad', 'Bool')]
    terms_q = ['rzero', 'xb', 'latchp', '$1', '$2']
    if grammar == 'G_domain':
        terms_q.append('(+ (* $1 xb) $2)')
    xa_bind = '(+ (* $1 xb) $2)'
    q_valid = f'(=> (and (= da 0) seenp) (= {xa_bind} latchp))'
    bad_q = f'(or bad (not {q_valid}))'
    methods = [
        dict(name='bindq', args=[dict(name='wq', type='Real'), dict(name='bq', type='Real')],
             **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, dict(da='1', xa=xa_bind, seenq='true', bad=bad_q))
                          + [f'(= ok (not {bad_q}))']),
             terms=dict(Real=terms_q)),
        dict(name='probe', args=[], **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, {}) + ['(= ok (not bad))']),
             terms=dict(Real=['latchp'])),
    ]
    return dict(
        task='T4_takeover_1input',
        grammar=grammar,
        m1='bindq',
        m2='probe',
        spec=dict(
            name=f't4_{grammar}',
            preamble=PREAMBLE,
            state=[dict(name=n, type=t) for n, t in variables],
            states_equal=state_eq(variables),
            precondition='(and (= da 0) seenp (not seenq) (= xa latchp) (not bad))',
            methods=methods,
            predicates=REAL_EQ,
        ),
    )


def build_t5(grammar):
    variables = [('latchp', 'Real'), ('xba', 'Real'), ('xbb', 'Real'), ('checked', 'Bool'), ('bad', 'Bool')]
    terms_q = ['rzero', 'latchp', 'xba', 'xbb', '$1', '$2']
    if grammar == 'G_domain':
        terms_q += ['(+ (* $1 xba) $2)', '(+ (* $1 xbb) $2)']
    guard_ok = either(['(= (+ (* $1 xba) $2) latchp)', '(= (+ (* $1 xbb) $2) latchp)'])
    bad_q = f'(or bad (not {guard_ok}))'
    methods = [
        dict(name='checkvar', args=[dict(name='wq', type='Real'), dict(name='bq', type='Real')],
             **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, dict(checked='true', bad=bad_q)) + [f'(= ok (not {bad_q}))']),
             terms=dict(Real=terms_q)),
        dict(name='probe', args=[], **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, {}) + ['(= ok (not bad))']),
             terms=dict(Real=['latchp'])),
    ]
    return dict(
        task='T5_takeover_var_source',
        grammar=grammar,
        m1='checkvar',
        m2='probe',
        spec=dict(
            name=f't5_{grammar}',
            preamble=PREAMBLE,
            state=[dict(name=n, type=t) for n, t in variables],
            states_equal=state_eq(variables),
            precondition='(and (not checked) (not bad))',
            methods=methods,
            predicates=REAL_EQ,
        ),
    )


def build_t6(grammar):
    variables = [('latchp', 'Real'), ('xba', 'Real'), ('xca', 'Real'),
                 ('xbb', 'Real'), ('xcb', 'Real'), ('checked', 'Bool'), ('bad', 'Bool')]
    terms_q = ['rzero', 'latchp', 'xba', 'xca', 'xbb', 'xcb', '$1', '$2', '$3']
    if grammar == 'G_domain':
        terms_q += [
            '(* $1 xba)', '(* $2 xca)', '(* $1 xbb)', '(* $2 xcb)',
            '(+ (* $1 xba) (* $2 xca) $3)',
            '(+ (* $1 xbb) (* $2 xcb) $3)',
        ]
    guard_ok = either([
        '(= (+ (* $1 xba) (* $2 xca) $3) latchp)',
        '(= (+ (* $1 xbb) (* $2 xcb) $3) latchp)',
    ])
    bad_q = f'(or bad (not {guard_ok}))'
    methods = [
        dict(name='checkjoint',
             args=[dict(name='wq', type='Real'), dict(name='uq', type='Real'), dict(name='bq', type='Real')],
             **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, dict(checked='true', bad=bad_q)) + [f'(= ok (not {bad_q}))']),
             terms=dict(Real=terms_q)),
        dict(name='probe', args=[], **{'return': [dict(name='ok', type='Bool')]},
             requires='true',
             ensures=both(unchanged(variables, {}) + ['(= ok (not bad))']),
             terms=dict(Real=['latchp'])),
    ]
    return dict(
        task='T6_takeover_2input_atomic',
        grammar=grammar,
        m1='checkjoint',
        m2='probe',
        spec=dict(
            name=f't6_{grammar}',
            preamble=PREAMBLE,
            state=[dict(name=n, type=t) for n, t in variables],
            states_equal=state_eq(variables),
            precondition='(and (not checked) (not bad))',
            methods=methods,
            predicates=REAL_EQ,
        ),
    )


BUILDERS = [build_t1, build_t2, build_t3, build_t4, build_t5, build_t6]
GRAMMARS = ['G_atomic', 'G_domain']
HEURISTICS = [
    ('simple', []),
    ('poke', ['--poke']),
    ('poke2', ['--poke2']),
]
LATTICE_TASKS = {'T5_takeover_var_source', 'T6_takeover_2input_atomic'}


def all_specs():
    rows = []
    for builder in BUILDERS:
        for g in GRAMMARS:
            rows.append(builder(g))
    return rows


def serialize(spec):
    return json.dumps(spec, indent=2) + '\n'
