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

impl Value {
    /// The entry with this name, or `Nothing`.
    pub fn at(&self, name: &str) -> &Value {
        let found = self.entries().iter().find(|(known, _)| known == name);
        found.map_or(&Value::Nothing, |(_, value)| value)
    }

    pub fn text(&self) -> &str {
        match self {
            Value::Text(text) => text,
            _ => "",
        }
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
}
