package store_test

import (
	"context"
	"errors"
	"testing"
	"time"

	"example.com/app/internal/store"
	"example.com/app/internal/storetest"
)

func mkUser(t *testing.T, st *store.Store, name string) *store.User {
	t.Helper()
	u := &store.User{Username: name, AuthSalt: []byte{1}, AuthHash: []byte{1}, KEKSalt: []byte{1}, WrappedDEK: []byte{1}, EscrowDEK: []byte{1}}
	if err := st.CreateUser(context.Background(), u); err != nil {
		t.Fatal(err)
	}
	return u
}

func TestSchemaIdempotentAndUsers(t *testing.T) {
	st := storetest.New(t)
	ctx := context.Background()
	u := mkUser(t, st, "Alice")
	if err := st.CreateUser(ctx, &store.User{Username: "ALICE", AuthSalt: []byte{1}, AuthHash: []byte{1}, KEKSalt: []byte{1}, WrappedDEK: []byte{1}, EscrowDEK: []byte{1}}); !errors.Is(err, store.ErrExists) {
		t.Errorf("duplicate: %v", err)
	}
	got, err := st.UserByName(ctx, "aLiCe")
	if err != nil || got.ID != u.ID || got.Theme.Mode != "default" || got.Theme.Color != nil {
		t.Errorf("lookup %+v %v", got, err)
	}
	col := "#059669"
	if err := st.SetTheme(ctx, u.ID, store.Theme{Mode: "dark", Color: &col}); err != nil {
		t.Fatal(err)
	}
	if got, err = st.UserByID(ctx, u.ID); err != nil || got.Theme.Mode != "dark" || got.Theme.Color == nil || *got.Theme.Color != col {
		t.Errorf("SetTheme %+v %v", got, err)
	}
	if _, err := st.UserByName(ctx, "nobody"); !errors.Is(err, store.ErrNotFound) {
		t.Error("missing user")
	}
}

func TestSetupOnce(t *testing.T) {
	st := storetest.New(t)
	ctx := context.Background()
	admin := &store.User{Username: "admin", IsAdmin: true, AuthSalt: []byte{1}, AuthHash: []byte{1}, KEKSalt: []byte{1}, WrappedDEK: []byte{1}, EscrowDEK: []byte{1}}
	meta := map[string][]byte{store.MetaEscrowPub: {1}, store.MetaEscrowPriv: {2}, store.MetaMasterSalt: {3}}
	if err := st.Setup(ctx, meta, admin); err != nil {
		t.Fatal(err)
	}
	if err := st.Setup(ctx, meta, &store.User{Username: "admin2"}); !errors.Is(err, store.ErrAlreadySetUp) {
		t.Errorf("second setup: %v", err)
	}
	if done, _ := st.IsSetUp(ctx); !done {
		t.Error("IsSetUp")
	}
}

func TestSessionsExpiryAndRevoke(t *testing.T) {
	st := storetest.New(t)
	ctx := context.Background()
	u := mkUser(t, st, "bob")
	for _, s := range []struct {
		h   byte
		exp time.Duration
	}{{1, time.Hour}, {2, time.Hour}, {3, -time.Hour}} {
		if err := st.CreateSession(ctx, []byte{s.h}, u.ID, []byte("w"), time.Now().Add(s.exp)); err != nil {
			t.Fatal(err)
		}
	}
	if _, err := st.GetSession(ctx, []byte{3}); !errors.Is(err, store.ErrNotFound) {
		t.Error("expired session returned")
	}
	if err := st.SavePassword(ctx, u, []byte{1}); err != nil {
		t.Fatal(err)
	}
	if _, err := st.GetSession(ctx, []byte{1}); err != nil {
		t.Error("kept session lost")
	}
	if _, err := st.GetSession(ctx, []byte{2}); !errors.Is(err, store.ErrNotFound) {
		t.Error("other session not revoked")
	}
	if err := st.SavePassword(ctx, u, nil); err != nil {
		t.Fatal(err)
	}
	if _, err := st.GetSession(ctx, []byte{1}); !errors.Is(err, store.ErrNotFound) {
		t.Error("nil keep must revoke all")
	}
	if err := st.ReapSessions(ctx); err != nil {
		t.Fatal(err)
	}
}

func TestAllUsers(t *testing.T) {
	st := storetest.New(t)
	for _, n := range []string{"bob", "Alice", "carol"} {
		mkUser(t, st, n)
	}
	us, err := st.AllUsers(context.Background())
	if err != nil || len(us) != 3 || us[0].Username != "Alice" || us[1].Username != "bob" || us[2].Username != "carol" {
		t.Errorf("AllUsers %v %v", us, err)
	}
}
