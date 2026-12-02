package internal_test

import (
	"bytes"
	"context"
	"flag"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"

	"github.com/rayakame/sqlc-gen-better-python/internal"
	"github.com/rayakame/sqlc-gen-better-python/internal/config"
	"github.com/sqlc-dev/plugin-sdk-go/metadata"
	"github.com/sqlc-dev/plugin-sdk-go/plugin"
)

const (
	goldenDirPerm  = 0o750
	goldenFilePerm = 0o600
	goldenBaseDir  = "testdata/golden"
	versionStub    = "<VERSION>"
	colParamOne    = 1
	colParamTwo    = 2
)

var updateGolden = flag.Bool("update", false, "rewrite golden snapshot files under internal/testdata/golden")

func goldenPostgresCatalog() *plugin.Catalog {
	return &plugin.Catalog{
		DefaultSchema: "public",
		Schemas: []*plugin.Schema{{
			Name: "public",
			Enums: []*plugin.Enum{{
				Name: "mood",
				Vals: []string{"happy", "sad", "24h"},
			}},
			Tables: []*plugin.Table{{
				Rel: &plugin.Identifier{Name: "users"},
				Columns: []*plugin.Column{
					{Name: "id", NotNull: true, Type: &plugin.Identifier{Name: "int4"}},
					{Name: "name", NotNull: true, Type: &plugin.Identifier{Name: "text"}},
					{Name: "mood", NotNull: true, Type: &plugin.Identifier{Name: "mood"}},
					{Name: "prefs", NotNull: false, Type: &plugin.Identifier{Name: "jsonb"}},
				},
			}},
		}},
	}
}

func goldenPostgresQueries() []*plugin.Query {
	userTable := &plugin.Identifier{Name: "users"}
	idCol := &plugin.Column{Name: "id", NotNull: true, Type: &plugin.Identifier{Name: "int4"}, Table: userTable}
	nameCol := &plugin.Column{Name: "name", NotNull: true, Type: &plugin.Identifier{Name: "text"}, Table: userTable}
	moodCol := &plugin.Column{Name: "mood", NotNull: true, Type: &plugin.Identifier{Name: "mood"}, Table: userTable}
	prefsCol := &plugin.Column{Name: "prefs", NotNull: false, Type: &plugin.Identifier{Name: "jsonb"}, Table: userTable}

	return []*plugin.Query{
		{
			Name:     "GetUser",
			Cmd:      metadata.CmdOne,
			Text:     "SELECT id, name, mood, prefs FROM users WHERE id = $1 LIMIT 1",
			Filename: "queries.sql",
			Columns:  []*plugin.Column{idCol, nameCol, moodCol, prefsCol},
			Params:   []*plugin.Parameter{{Number: colParamOne, Column: idCol}},
		},
		{
			Name:     "ListUsersByMood",
			Cmd:      metadata.CmdMany,
			Text:     "SELECT id, name, mood, prefs FROM users WHERE mood = $1 ORDER BY id",
			Filename: "queries.sql",
			Columns:  []*plugin.Column{idCol, nameCol, moodCol, prefsCol},
			Params:   []*plugin.Parameter{{Number: colParamOne, Column: moodCol}},
		},
		{
			Name:     "UpdateUserPrefs",
			Cmd:      metadata.CmdExecRows,
			Text:     "UPDATE users SET prefs = $2 WHERE id = $1",
			Filename: "queries.sql",
			Params: []*plugin.Parameter{
				{Number: colParamOne, Column: idCol},
				{Number: colParamTwo, Column: prefsCol},
			},
		},
		{
			Name:     "DeleteUser",
			Cmd:      metadata.CmdExecResult,
			Text:     "DELETE FROM users WHERE id = $1",
			Filename: "queries.sql",
			Params:   []*plugin.Parameter{{Number: colParamOne, Column: idCol}},
		},
		{
			Name:     "CopyUsers",
			Cmd:      metadata.CmdCopyFrom,
			Text:     "COPY users (id, name) FROM STDIN",
			Filename: "queries.sql",
			InsertIntoTable: &plugin.Identifier{
				Name: "users",
			},
			Params: []*plugin.Parameter{
				{Number: colParamOne, Column: idCol},
				{Number: colParamTwo, Column: nameCol},
			},
		},
	}
}

func goldenSQLiteCatalog() *plugin.Catalog {
	return &plugin.Catalog{
		DefaultSchema: "main",
		Schemas: []*plugin.Schema{{
			Name: "main",
			Tables: []*plugin.Table{{
				Rel: &plugin.Identifier{Name: "items"},
				Columns: []*plugin.Column{
					{Name: "id", NotNull: true, Type: &plugin.Identifier{Name: "integer"}},
					{Name: "name", NotNull: true, Type: &plugin.Identifier{Name: "text"}},
					{Name: "created_at", NotNull: true, Type: &plugin.Identifier{Name: "datetime"}},
					{Name: "active", NotNull: true, Type: &plugin.Identifier{Name: "boolean"}},
				},
			}},
		}},
	}
}

func goldenSQLiteQueries() []*plugin.Query {
	itemTable := &plugin.Identifier{Name: "items"}
	idCol := &plugin.Column{Name: "id", NotNull: true, Type: &plugin.Identifier{Name: "integer"}, Table: itemTable}
	nameCol := &plugin.Column{Name: "name", NotNull: true, Type: &plugin.Identifier{Name: "text"}, Table: itemTable}
	createdCol := &plugin.Column{Name: "created_at", NotNull: true, Type: &plugin.Identifier{Name: "datetime"}, Table: itemTable}
	activeCol := &plugin.Column{Name: "active", NotNull: true, Type: &plugin.Identifier{Name: "boolean"}, Table: itemTable}
	idsSliceCol := &plugin.Column{
		Name:         "ids",
		NotNull:      true,
		IsSqlcSlice:  true,
		Type:         &plugin.Identifier{Name: "integer"},
		OriginalName: "ids",
	}

	return []*plugin.Query{
		{
			Name:     "InsertItem",
			Cmd:      metadata.CmdExecLastId,
			Text:     "INSERT INTO items (name, created_at, active) VALUES (?, ?, ?)",
			Filename: "queries.sql",
			Params: []*plugin.Parameter{
				{Number: colParamOne, Column: nameCol},
				{Number: colParamTwo, Column: createdCol},
				{Number: 3, Column: activeCol},
			},
		},
		{
			Name:     "GetItem",
			Cmd:      metadata.CmdOne,
			Text:     "SELECT id, name, created_at, active FROM items WHERE id = ? LIMIT 1",
			Filename: "queries.sql",
			Columns:  []*plugin.Column{idCol, nameCol, createdCol, activeCol},
			Params:   []*plugin.Parameter{{Number: colParamOne, Column: idCol}},
		},
		{
			Name:     "ListItemsByIds",
			Cmd:      metadata.CmdMany,
			Text:     "SELECT id, name, created_at, active FROM items WHERE id IN (/*SLICE:ids*/?) ORDER BY id",
			Filename: "queries.sql",
			Columns:  []*plugin.Column{idCol, nameCol, createdCol, activeCol},
			Params:   []*plugin.Parameter{{Number: colParamOne, Column: idsSliceCol}},
		},
	}
}

func goldenMySQLCatalog() *plugin.Catalog {
	return &plugin.Catalog{
		DefaultSchema: "app",
		Schemas: []*plugin.Schema{{
			Name: "app",
			Enums: []*plugin.Enum{{
				Name: "tasks_status",
				Vals: []string{"open", "done"},
			}},
			Tables: []*plugin.Table{{
				Rel: &plugin.Identifier{Name: "tasks"},
				Columns: []*plugin.Column{
					{Name: "id", NotNull: true, Type: &plugin.Identifier{Name: "int"}},
					{Name: "title", NotNull: true, Type: &plugin.Identifier{Name: "varchar"}},
					{Name: "status", NotNull: true, Type: &plugin.Identifier{Name: "tasks_status"}},
					{Name: "done", NotNull: true, Length: 1, Type: &plugin.Identifier{Name: "tinyint"}},
				},
			}},
		}},
	}
}

func goldenMySQLQueries() []*plugin.Query {
	taskTable := &plugin.Identifier{Name: "tasks"}
	idCol := &plugin.Column{Name: "id", NotNull: true, Type: &plugin.Identifier{Name: "int"}, Table: taskTable}
	titleCol := &plugin.Column{Name: "title", NotNull: true, Type: &plugin.Identifier{Name: "varchar"}, Table: taskTable}
	statusCol := &plugin.Column{Name: "status", NotNull: true, Type: &plugin.Identifier{Name: "tasks_status"}, Table: taskTable}
	doneCol := &plugin.Column{Name: "done", NotNull: true, Length: 1, Type: &plugin.Identifier{Name: "tinyint"}, Table: taskTable}
	idsSliceCol := &plugin.Column{
		Name:         "ids",
		NotNull:      true,
		IsSqlcSlice:  true,
		Type:         &plugin.Identifier{Name: "int"},
		OriginalName: "ids",
	}

	return []*plugin.Query{
		{
			Name:     "InsertTask",
			Cmd:      metadata.CmdExecLastId,
			Text:     "INSERT INTO tasks (title, status, done) VALUES (?, ?, ?)",
			Filename: "queries.sql",
			Params: []*plugin.Parameter{
				{Number: colParamOne, Column: titleCol},
				{Number: colParamTwo, Column: statusCol},
				{Number: 3, Column: doneCol},
			},
		},
		{
			Name:     "GetTask",
			Cmd:      metadata.CmdOne,
			Text:     "SELECT id, title, status, done FROM tasks WHERE id = ? LIMIT 1",
			Filename: "queries.sql",
			Columns:  []*plugin.Column{idCol, titleCol, statusCol, doneCol},
			Params:   []*plugin.Parameter{{Number: colParamOne, Column: idCol}},
		},
		{
			Name:     "ListTasksByIds",
			Cmd:      metadata.CmdMany,
			Text:     "SELECT id, title, status, done FROM tasks WHERE id IN (/*SLICE:ids*/?) ORDER BY id",
			Filename: "queries.sql",
			Columns:  []*plugin.Column{idCol, titleCol, statusCol, doneCol},
			Params:   []*plugin.Parameter{{Number: colParamOne, Column: idsSliceCol}},
		},
	}
}

func normalizeGolden(content []byte) []byte {
	out := bytes.ReplaceAll(
		content,
		[]byte("#   sqlc-gen-better-python "+config.PluginVersion+"\n"),
		[]byte("#   sqlc-gen-better-python "+versionStub+"\n"),
	)
	if sqlcVer := os.Getenv("SQLC_VERSION"); sqlcVer != "" {
		out = bytes.ReplaceAll(out, []byte("#   sqlc "+sqlcVer+"\n"), []byte("#   sqlc \n"))
	}

	return out
}

func checkGoldenFiles(t *testing.T, scenario string, files []*plugin.File) {
	t.Helper()

	scenarioDir := filepath.Join(goldenBaseDir, scenario)
	if *updateGolden {
		if err := os.RemoveAll(scenarioDir); err != nil {
			t.Fatalf("removing old golden dir %s: %v", scenarioDir, err)
		}
		if err := os.MkdirAll(scenarioDir, goldenDirPerm); err != nil {
			t.Fatalf("creating golden dir %s: %v", scenarioDir, err)
		}
		for _, f := range files {
			target := filepath.Join(scenarioDir, f.Name+".golden")
			if err := os.WriteFile(target, normalizeGolden(f.Contents), goldenFilePerm); err != nil {
				t.Fatalf("writing golden %s: %v", target, err)
			}
		}

		return
	}

	entries, err := os.ReadDir(scenarioDir)
	if err != nil {
		t.Fatalf("reading golden dir %s (run with -update to generate): %v", scenarioDir, err)
	}

	wantNames := make([]string, 0, len(entries))
	for _, entry := range entries {
		if strings.HasSuffix(entry.Name(), ".golden") {
			wantNames = append(wantNames, strings.TrimSuffix(entry.Name(), ".golden"))
		}
	}
	slices.Sort(wantNames)

	gotNames := fileNames(files)
	if !slices.Equal(gotNames, wantNames) {
		t.Fatalf("generated file set = %v, want %v (run with -update to refresh)", gotNames, wantNames)
	}

	for _, f := range files {
		target := filepath.Join(scenarioDir, f.Name+".golden")
		want, readErr := os.ReadFile(target) //nolint:gosec // test fixture path under testdata/golden
		if readErr != nil {
			t.Fatalf("reading golden %s: %v", target, readErr)
		}
		got := normalizeGolden(f.Contents)
		if !bytes.Equal(got, want) {
			t.Errorf("golden mismatch for %s/%s (run `go test ./internal -run TestGolden -update` to refresh)", scenario, f.Name)
		}
	}
}

func TestGolden(t *testing.T) {
	t.Parallel()

	pgWithConverterOpts := `{"package":"app.db","sql_driver":"asyncpg","model_type":"dataclass","emit_classes":true,"emit_init_file":true,"docstrings":"google","converters":[{"name":"prefs","py_type":{"import":"app.conv","package":"Prefs","type":"Prefs"},"to_db":"app.conv.encode_prefs","from_db":"app.conv.decode_prefs"}],"overrides":[{"column":"users.name","py_type":{"import":"collections","package":"UserString","type":"UserString"}},{"column":"users.prefs","converter":"prefs"}]}`

	cases := []struct {
		name    string
		engine  string
		catalog func() *plugin.Catalog
		queries func() []*plugin.Query
		options string
	}{
		{
			name:    "asyncpg_dataclass_classes",
			engine:  "postgresql",
			catalog: goldenPostgresCatalog,
			queries: goldenPostgresQueries,
			options: pgWithConverterOpts,
		},
		{
			name:    "asyncpg_attrs_functions",
			engine:  "postgresql",
			catalog: goldenPostgresCatalog,
			queries: goldenPostgresQueries,
			options: `{"package":"app.db","sql_driver":"asyncpg","model_type":"attrs","emit_classes":false,"emit_init_file":true,"omit_unused_models":true,"docstrings":"numpy"}`,
		},
		{
			name:    "asyncpg_msgspec_omit_tc",
			engine:  "postgresql",
			catalog: goldenPostgresCatalog,
			queries: goldenPostgresQueries,
			options: `{"package":"app.db","sql_driver":"asyncpg","model_type":"msgspec","emit_classes":true,"emit_init_file":false,"omit_typechecking_block":true,"docstrings":"pep257"}`,
		},
		{
			name:    "asyncpg_pydantic_functions",
			engine:  "postgresql",
			catalog: goldenPostgresCatalog,
			queries: goldenPostgresQueries,
			options: `{"package":"app.db","sql_driver":"asyncpg","model_type":"pydantic","emit_classes":false,"emit_init_file":false,"docstrings":"none"}`,
		},
		{
			name:    "psycopg_async_functions",
			engine:  "postgresql",
			catalog: goldenPostgresCatalog,
			queries: goldenPostgresQueries,
			options: `{"package":"app.db","sql_driver":"psycopg_async","model_type":"dataclass","emit_classes":false,"emit_init_file":false,"docstrings":"google"}`,
		},
		{
			name:    "psycopg_sync_classes",
			engine:  "postgresql",
			catalog: goldenPostgresCatalog,
			queries: goldenPostgresQueries,
			options: `{"package":"app.db","sql_driver":"psycopg_sync","model_type":"dataclass","emit_classes":true,"emit_init_file":false,"docstrings":"google"}`,
		},
		{
			name:    "sqlite3_functions",
			engine:  "sqlite",
			catalog: goldenSQLiteCatalog,
			queries: goldenSQLiteQueries,
			options: `{"package":"app.db","sql_driver":"sqlite3","model_type":"dataclass","emit_classes":false,"emit_init_file":false,"docstrings":"google"}`,
		},
		{
			name:    "aiosqlite_attrs_speedups",
			engine:  "sqlite",
			catalog: goldenSQLiteCatalog,
			queries: goldenSQLiteQueries,
			options: `{"package":"app.db","sql_driver":"aiosqlite","model_type":"attrs","emit_classes":true,"emit_init_file":false,"speedups":true,"omit_kwargs_limit":1,"docstrings":"numpy"}`,
		},
		{
			name:    "turso_sync_speedups",
			engine:  "sqlite",
			catalog: goldenSQLiteCatalog,
			queries: goldenSQLiteQueries,
			options: `{"package":"app.db","sql_driver":"turso_sync","model_type":"dataclass","emit_classes":false,"emit_init_file":false,"speedups":true,"docstrings":"google"}`,
		},
		{
			name:    "pymysql_functions",
			engine:  "mysql",
			catalog: goldenMySQLCatalog,
			queries: goldenMySQLQueries,
			options: `{"package":"app.db","sql_driver":"pymysql","model_type":"dataclass","emit_classes":false,"emit_init_file":false,"docstrings":"google"}`,
		},
		{
			name:    "asyncmy_classes",
			engine:  "mysql",
			catalog: goldenMySQLCatalog,
			queries: goldenMySQLQueries,
			options: `{"package":"app.db","sql_driver":"asyncmy","model_type":"dataclass","emit_classes":true,"emit_init_file":false,"docstrings":"google"}`,
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			t.Parallel()
			req := &plugin.GenerateRequest{
				Settings:      &plugin.Settings{Engine: tc.engine},
				Catalog:       tc.catalog(),
				Queries:       tc.queries(),
				PluginOptions: []byte(tc.options),
			}
			resp, err := internal.Handler(context.Background(), req)
			if err != nil {
				t.Fatalf("Handler failed: %v", err)
			}
			checkGoldenFiles(t, tc.name, resp.Files)
		})
	}
}
