//! What stands in a file, with all its names, before anybody knows whether it makes sense. Python and a
//! web page hand a factory over like this, see `python.rs` and `from_js.rs`.

/// One value of a JSON file, whatever it is.
#[derive(Clone, Default, PartialEq)]
pub enum Value {
    /// `null`, or not there at all.
    #[default]
    Nothing,
    YesOrNo(bool),
    Number(f64),
    Text(String),
    /// `[ ... ]`
    List(Vec<Value>),
    /// `{ "Ana": ..., "Ben": ... }`, in the order of the file.
    Entries(Vec<(String, Value)>),
}

/// For the rules of `check.rs`. They only ask once `format.rs` has seen that everything is what it must
/// be, so `Nothing` can only be an entry that was left out.
impl Value {
    pub fn at(&self, name: &str) -> &Value {
        let found = self.entries().iter().find(|(known, _)| known == name);
        found.map_or(&Value::Nothing, |(_, value)| value)
    }

    pub fn is_there(&self) -> bool {
        !matches!(self, Value::Nothing)
    }

    pub fn is_yes(&self) -> bool {
        matches!(self, Value::YesOrNo(true))
    }

    /// 0 if it was left out.
    pub fn number(&self) -> f64 {
        match self {
            Value::Number(number) => *number,
            _ => 0.0,
        }
    }

    pub fn whole(&self) -> u64 {
        self.number() as u64
    }

    pub fn text(&self) -> &str {
        match self {
            Value::Text(text) => text,
            _ => "",
        }
    }

    pub fn list(&self) -> &[Value] {
        match self {
            Value::List(values) => values,
            _ => &[],
        }
    }

    pub fn texts(&self) -> Vec<&str> {
        self.list().iter().map(Value::text).collect()
    }

    pub fn entries(&self) -> &[(String, Value)] {
        match self {
            Value::Entries(entries) => entries,
            _ => &[],
        }
    }

    pub fn names(&self) -> Vec<&str> {
        self.entries().iter().map(|(name, _)| &**name).collect()
    }

    pub fn has(&self, name: &str) -> bool {
        self.at(name).is_there()
    }

    /// The same entries, but for this one.
    pub fn with(&self, name: &str, value: impl Into<Value>) -> Value {
        let others = self.entries().iter().filter(|(known, _)| known != name);
        let mut entries: Vec<_> = others.cloned().collect();
        entries.push((name.to_string(), value.into()));
        Value::Entries(entries)
    }
}

/// `entries! { "start": 0, "end": 480 }`
macro_rules! entries {
    ($($name:literal: $value:expr),* $(,)?) => {
        $crate::value::Value::Entries(vec![
            $(($name.to_string(), $crate::value::Value::from($value))),*
        ])
    };
}
pub(crate) use entries;

/// For the numbers that `numbers.rs` makes of a factory.
impl Value {
    /// One more entry, or nothing.
    pub fn add_if_there<Any: Into<Value>>(&mut self, name: &str, value: Option<Any>) {
        if let (Value::Entries(entries), Some(value)) = (self, value) {
            entries.push((name.to_string(), value.into()));
        }
    }
}

// Each of these lets `into()` make a `Value` of another type.
impl From<bool> for Value {
    fn from(yes: bool) -> Value {
        Value::YesOrNo(yes)
    }
}

impl From<f64> for Value {
    fn from(number: f64) -> Value {
        Value::Number(number)
    }
}

/// An f64 holds each of ours exactly: they are far below 2^53.
impl From<u64> for Value {
    fn from(number: u64) -> Value {
        Value::Number(number as f64)
    }
}

impl From<usize> for Value {
    fn from(number: usize) -> Value {
        Value::Number(number as f64)
    }
}

impl From<&str> for Value {
    fn from(text: &str) -> Value {
        Value::Text(text.to_string())
    }
}

impl From<String> for Value {
    fn from(text: String) -> Value {
        Value::Text(text)
    }
}

impl From<&[f64]> for Value {
    fn from(numbers: &[f64]) -> Value {
        Value::List(numbers.iter().copied().map(Value::Number).collect())
    }
}

impl From<Vec<Value>> for Value {
    fn from(values: Vec<Value>) -> Value {
        Value::List(values)
    }
}

impl<Any: Into<Value>> From<Option<Any>> for Value {
    fn from(maybe: Option<Any>) -> Value {
        maybe.map_or(Value::Nothing, Any::into)
    }
}
