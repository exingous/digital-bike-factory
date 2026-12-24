"""The money of a factory (D-045). Its file has dollars; we count in whole cents, which add up
exactly."""

from bikefactory.factory import DataError, Factory, Money


def money_of(factory: Factory) -> Money:
    if factory.money is None:
        raise DataError('this factory file has no "money", so nobody can say what it earns')
    return factory.money


def cents(amount: float) -> int:
    return round(amount * 100)  # the file has no smaller parts


def wages_a_day(factory: Factory) -> int:
    """In cents, for everybody's shift."""
    an_hour = money_of(factory).wages_an_hour
    people = [(worker.shift, an_hour.worker) for worker in factory.workers.values()]
    people += [(mechanic.shift, an_hour.mechanic) for mechanic in factory.mechanics.values()]
    return round(sum(factory.shifts[shift].minutes * cents(wage) for shift, wage in people) / 60)
