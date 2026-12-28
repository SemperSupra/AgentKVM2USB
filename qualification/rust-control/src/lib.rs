//! Offline, single-threaded handoff model. No device or network access.
//! The caller owns a monotonic millisecond clock and local consent decisions.
use std::rc::Rc;
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Driver {
    Human(String),
    Agent(String),
    Automation(String),
}
#[derive(Clone, Debug)]
pub struct Grant(Rc<Driver>);
pub struct Queued(Grant, u64);
#[derive(Default)]
pub struct Seat {
    active: Option<Grant>,
    cleanup: Option<Grant>,
    stop: bool,
    admitted: u64,
    sent: u64,
    until: u64,
    now: u64,
}
impl Seat {
    pub fn tick(&mut self, now: u64) {
        self.now = self.now.max(now);
        if self.now >= self.until {
            self.revoke()
        }
    }
    pub fn driver(&self) -> Option<&Driver> {
        self.active.as_ref().map(|g| g.0.as_ref())
    }
    pub fn grant(&mut self, who: Driver, until: u64) -> Option<Grant> {
        let (Driver::Human(name) | Driver::Agent(name) | Driver::Automation(name)) = &who;
        if name.trim().is_empty()
            || self.stop
            || self.active.is_some()
            || self.cleanup.is_some()
            || until <= self.now
        {
            return None;
        }
        self.until = until;
        self.admitted = 0;
        self.sent = 0;
        let g = Grant(Rc::new(who));
        self.active = Some(g.clone());
        Some(g)
    }
    fn valid(&self, g: &Grant) -> bool {
        self.active.as_ref().is_some_and(|p| Rc::ptr_eq(&p.0, &g.0))
    }
    pub fn queue(&mut self, g: &Grant, seq: u64) -> Option<Queued> {
        if !self.valid(g) || self.admitted.checked_add(1) != Some(seq) {
            return None;
        }
        self.admitted = seq;
        Some(Queued(g.clone(), seq))
    }
    pub fn dispatch(&mut self, q: &Queued, now: u64, send: impl FnOnce() -> bool) -> bool {
        self.tick(now);
        if !self.valid(&q.0) || self.sent.checked_add(1) != Some(q.1) {
            return false;
        }
        self.sent = q.1;
        if send() {
            true
        } else {
            self.revoke();
            false
        }
    }
    pub fn revoke(&mut self) {
        if let Some(g) = self.active.take() {
            self.cleanup = Some(g)
        }
    }
    pub fn stop(&mut self) {
        self.stop = true;
        self.revoke()
    }
    pub fn neutral(&mut self, old: &Grant, keys_up: bool, buttons_up: bool) -> bool {
        if keys_up
            && buttons_up
            && self
                .cleanup
                .as_ref()
                .is_some_and(|g| Rc::ptr_eq(&g.0, &old.0))
        {
            self.cleanup = None;
            true
        } else {
            false
        }
    }
    pub fn reset(&mut self) -> bool {
        if !self.stop || self.cleanup.is_some() {
            return false;
        }
        self.stop = false;
        true
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    fn human() -> Driver {
        Driver::Human("operator".into())
    }
    #[test]
    fn preempt() {
        for d in [Driver::Agent("a".into()), Driver::Automation("a".into())] {
            let mut s = Seat::default();
            assert!(s.driver().is_none());
            let p = s.grant(d.clone(), 100).unwrap();
            let mut inner = Seat::default();
            inner.grant(d, 100).unwrap();
            assert!(inner.queue(&p, 1).is_none());
            assert!(s.grant(human(), 100).is_none());
            assert!(s.queue(&p, 2).is_none());
            let a = s.queue(&p, 1).unwrap();
            assert!(s.queue(&p, 1).is_none());
            let b = s.queue(&p, 2).unwrap();
            assert!(s.dispatch(&a, 1, || true));
            assert!(!s.dispatch(&a, 2, || panic!()));
            s.revoke();
            s.tick(200);
            assert!(!s.neutral(&p, true, false));
            assert!(s.grant(human(), 300).is_none());
            assert!(s.neutral(&p, true, true));
            let h = s.grant(human(), 300).unwrap();
            assert_eq!(s.driver(), Some(&human()));
            assert!(!s.dispatch(&b, 201, || panic!()));
            s.stop();
            assert!(!s.reset());
            assert!(!s.neutral(&p, true, true));
            assert!(s.neutral(&h, true, true));
            assert!(s.grant(human(), 300).is_none());
            assert!(s.reset());
            assert!(s.driver().is_none());
        }
    }
    #[test]
    fn loss() {
        for expired in [true, false] {
            let mut s = Seat::default();
            let g = s.grant(human(), 5).unwrap();
            let q = s.queue(&g, 1).unwrap();
            assert!(!s.dispatch(&q, if expired { 5 } else { 4 }, || {
                assert!(!expired);
                false
            }));
            assert!(s.driver().is_none());
            assert!(s.grant(human(), 10).is_none());
            assert!(s.neutral(&g, true, true));
            s.grant(human(), 10).unwrap();
            assert!(!s.dispatch(&q, 6, || panic!()));
        }
    }
}
