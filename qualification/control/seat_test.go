package control

import (
	"testing"
	"time"
)

func TestHandoff(t *testing.T) {
	for _, role := range []Role{Agent, Automation} {
		t.Run(string(role), func(t *testing.T) {
			now := time.Unix(1, 0)
			end := now.Add(time.Minute)
			s := New("outer")
			other := New("inner")
			d := Driver{role, "one"}
			human := Driver{Human, "operator"}
			if s.Status(now).Driver.Name != "" {
				t.Fatal("must start view-only")
			}
			p, ok := s.Grant(d, now, end)
			if !ok {
				t.Fatal()
			}
			other.Grant(d, now, end)
			if _, ok := other.Admit(p, 1, now); ok {
				t.Fatal("wrong seat")
			}
			if _, ok := s.Grant(human, now, end); ok {
				t.Fatal("double driver")
			}
			if _, ok := s.Admit(p, 2, now); ok {
				t.Fatal("gap")
			}
			q, ok := s.Admit(p, 1, now)
			if !ok {
				t.Fatal()
			}
			if _, ok := s.Admit(p, 1, now); ok {
				t.Fatal("duplicate")
			}
			n := 0
			send := func() bool { n++; return true }
			if !s.Dispatch(q, now, send) || s.Dispatch(q, now, send) {
				t.Fatal("send once")
			}
			stale, _ := s.Admit(p, 2, now)
			s.Revoke()
			if s.Neutral(p, true, false) {
				t.Fatal("partial cleanup")
			}
			if _, ok := s.Grant(human, now, end); ok {
				t.Fatal("cleanup fence")
			}
			if !s.Neutral(p, true, true) {
				t.Fatal()
			}
			h, ok := s.Grant(human, now, end)
			if !ok || s.Status(now).Driver != human {
				t.Fatal()
			}
			if s.Dispatch(stale, now, send) || n != 1 {
				t.Fatal("old work escaped")
			}
			s.EmergencyStop()
			if s.Reset() || s.Neutral(p, true, true) || !s.Neutral(h, true, true) {
				t.Fatal("stop fence")
			}
			if _, ok := s.Grant(d, now, end); ok {
				t.Fatal("latched stop")
			}
			if !s.Reset() || s.Status(now).Driver.Name != "" {
				t.Fatal("automatic resume")
			}
		})
	}
}
func TestLoss(t *testing.T) {
	now := time.Unix(1, 0)
	end := now.Add(time.Second)
	for _, expired := range []bool{false, true} {
		s := New("test")
		p, _ := s.Grant(Driver{Agent, "a"}, now, end)
		q, _ := s.Admit(p, 1, now)
		when := now
		if expired {
			when = end
		}
		called := false
		if s.Dispatch(q, when, func() bool { called = true; return false }) || called == expired || !s.Status(when).CleanupRequired {
			t.Fatal("loss must revoke")
		}
	}
}
