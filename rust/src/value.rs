//! What stands in a file, with all its names, before anybody knows whether it makes sense. Python and a
//! web page hand a factory over like this, see `python.rs` and `from_js.rs`.

/// One value of a JSON file, whatever it is.
pub enum Value {
    /// `null`, or not there at all.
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
}
