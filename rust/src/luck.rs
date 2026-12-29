//! Luck that can be repeated: the same name always gives the same random numbers, on every computer
//! and in every browser.

/// A row of random numbers. The generator is xoshiro256++, a small one that is widely used
/// (prng.di.unimi.it): four whole numbers that are mixed again after each draw.
pub struct Luck {
    state: [u64; 4],
}

/// One number for a text, another one for nearly every other text (FNV-1a). Two that differ in one digit
/// never have the same. `wrapping_mul` lets a number that gets too large begin again at 0, which is wanted
/// here.
pub fn number_of(text: &str) -> u64 {
    let mix = |mixed: u64, byte| (mixed ^ u64::from(byte)).wrapping_mul(0x0100_0000_01b3);
    text.bytes().fold(0xcbf2_9ce4_8422_2325, mix)
}

impl Luck {
    /// Each name has a row of its own, like "orders of test 3, week 1".
    pub fn of(name: &str) -> Luck {
        let mut mixed = number_of(name); // SplitMix64 makes four of this one
        let mut next = || {
            mixed = mixed.wrapping_add(0x9e37_79b9_7f4a_7c15);
            let z = (mixed ^ (mixed >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
            let z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
            z ^ (z >> 31)
        };
        Luck {
            state: [next(), next(), next(), next()],
        }
    }

    fn next(&mut self) -> u64 {
        let s = &mut self.state;
        let drawn = s[0].wrapping_add(s[3]).rotate_left(23).wrapping_add(s[0]);
        let shifted = s[1] << 17;
        s[2] ^= s[0];
        s[3] ^= s[1];
        s[1] ^= s[2];
        s[0] ^= s[3];
        s[2] ^= shifted;
        s[3] = s[3].rotate_left(45);
        drawn
    }

    /// Any number from 0 up to 1, but not 1 itself.
    pub fn share(&mut self) -> f64 {
        const STEPS: u64 = 1 << 53; // as many as an f64 can tell apart
        (self.next() >> 11) as f64 / STEPS as f64
    }

    /// Any whole number below `end`: a place in a list of that length.
    pub fn below(&mut self, end: u64) -> u64 {
        ((u128::from(self.next()) * u128::from(end)) >> 64) as u64
    }

    /// Any whole number from the first to the last, both included.
    pub fn between(&mut self, first: u64, last: u64) -> u64 {
        first + self.below(last - first + 1)
    }

    /// Yes in so many percent of the cases.
    pub fn happens(&mut self, percent: f64) -> bool {
        self.share() * 100.0 < percent
    }

    /// How far from the average something is that varies by itself (a normal distribution): 1 is a
    /// typical distance. Two at once, because that is how they come out of the polar method.
    pub fn two_distances(&mut self) -> [f64; 2] {
        loop {
            // A point in a square, until one is within the circle.
            let (x, y) = (2.0 * self.share() - 1.0, 2.0 * self.share() - 1.0);
            let far = x * x + y * y;
            if far > 0.0 && far < 1.0 {
                let stretch = (-2.0 * libm::log(far) / far).sqrt();
                return [x * stretch, y * stretch];
            }
        }
    }

    /// So many of these distances.
    pub fn distances(&mut self, how_many: usize) -> Vec<f64> {
        let mut distances = Vec::with_capacity(how_many + 1);
        while distances.len() < how_many {
            distances.extend(self.two_distances());
        }
        distances.truncate(how_many); // the second one of the last two may be one too many
        distances
    }

    /// How long until something happens that comes at any moment, so often on average.
    pub fn time_until(&mut self, times: f64) -> f64 {
        -libm::log(1.0 - self.share()) / times
    }
}

#[cfg(test)]
mod tests {
    use super::Luck;

    #[test]
    fn the_generator_is_the_one_that_was_published() {
        // The first numbers of xoshiro256++ from the state 1, 2, 3, 4.
        let mut luck = Luck {
            state: [1, 2, 3, 4],
        };
        let published = [
            41943041,
            58720359,
            3588806011781223,
            3591011842654386,
            9228616714210784205,
            9973669472204895162,
        ];
        assert_eq!(published.map(|_| luck.next()), published);
    }

    #[test]
    fn a_name_gives_the_same_luck_on_every_computer() {
        // Worked out by a few lines of Python, to the last digit.
        let mut luck = Luck::of("orders of website 1, week 0");
        let distances = [-0.33725745071271584, -1.2157836528718384];
        assert_eq!(luck.two_distances(), distances);
        assert_eq!(luck.time_until(5.0), 0.01762248670851354);
        assert_eq!(luck.below(1000), 45);
    }
}
