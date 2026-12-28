// Package control models a single target on a serialized event loop.
// No transport, device handles or external authority are provided.
package control

import "time"

type Role string

const (
	Human      Role = "human"
	Agent      Role = "agent"
	Automation Role = "automation"
)

type Driver struct {
	Role Role
	Name string
}
type Permit struct {
	seat       *Seat
	generation uint64
	driver     Driver
}
type Pending struct {
	permit Permit
	seq    uint64
}
type Status struct {
	Target                   string
	Driver                   Driver
	Generation               uint64
	CleanupRequired, Stopped bool
}
type Seat struct {
	target                     string
	driver                     Driver
	generation, admitted, sent uint64
	until                      time.Time
	cleanup, stopped           bool
}

func New(target string) *Seat { return &Seat{target: target} }
func (s *Seat) expire(now time.Time) {
	if s.driver.Name != "" && !now.Before(s.until) {
		s.Revoke()
	}
}
func (s *Seat) Status(now time.Time) Status {
	s.expire(now)
	return Status{s.target, s.driver, s.generation, s.cleanup, s.stopped}
}

// Grant is called only by a trusted local authority after explicit approval.
func (s *Seat) Grant(d Driver, now, until time.Time) (Permit, bool) {
	s.expire(now)
	if s.target == "" || d.Name == "" || (d.Role != Human && d.Role != Agent && d.Role != Automation) ||
		s.driver.Name != "" || s.cleanup || s.stopped || !until.After(now) || s.generation == ^uint64(0) {
		return Permit{}, false
	}
	s.generation++
	s.driver = d
	s.until = until
	s.admitted, s.sent = 0, 0
	return Permit{s, s.generation, d}, true
}
func (s *Seat) valid(p Permit, now time.Time) bool {
	s.expire(now)
	return p.seat == s && p.generation == s.generation && p.driver == s.driver && s.driver.Name != "" && !s.stopped && !s.cleanup
}
func (s *Seat) Admit(p Permit, seq uint64, now time.Time) (Pending, bool) {
	if !s.valid(p, now) || seq == 0 || seq != s.admitted+1 {
		return Pending{}, false
	}
	s.admitted = seq
	return Pending{p, seq}, true
}

// Dispatch rechecks immediately before a synchronous local send.
// A successful send never establishes target receipt.
func (s *Seat) Dispatch(q Pending, now time.Time, send func() bool) bool {
	if !s.valid(q.permit, now) || q.seq == 0 || q.seq != s.sent+1 || send == nil {
		return false
	}
	s.sent = q.seq
	if !send() {
		s.Revoke()
		return false
	}
	return true
}

// Revoke precedes human takeover, loss of focus, detach or link loss.
func (s *Seat) Revoke() {
	if s.driver.Name != "" {
		s.cleanup = true
	}
	s.driver = Driver{}
}
func (s *Seat) EmergencyStop() { s.stopped = true; s.Revoke() }

// Neutral must report successful all-keys and all-buttons release for this generation.
func (s *Seat) Neutral(p Permit, keysUp, buttonsUp bool) bool {
	if p.seat != s || p.generation != s.generation || !s.cleanup || !keysUp || !buttonsUp {
		return false
	}
	s.cleanup = false
	return true
}

// Reset is local only. It never restores the old driver.
func (s *Seat) Reset() bool {
	if s.cleanup || !s.stopped {
		return false
	}
	s.stopped = false
	return true
}
