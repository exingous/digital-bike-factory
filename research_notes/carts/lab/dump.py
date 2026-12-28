from lab import *
r = inner(Runs(factory(MEGA), "tuning").started([39001])[0])
for m in (1440, 2880, 5760, 14400): print(core.dump_lab(r.with_rules(*RULES[sys.argv[1]]), rule_for_rust(method_called("expert").rule), m))
