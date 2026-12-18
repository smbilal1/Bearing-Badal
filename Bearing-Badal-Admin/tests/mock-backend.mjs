// Contract fixtures only. This server never reads backend/.env or connects to a database.
import { createServer } from "node:http";
import { randomUUID } from "node:crypto";

/** The token of the one valid "forgot password" link in these fixtures. */
export const RESET_TOKEN = "valid-reset-token-for-portal-tests";

export async function mockBackend(port) {
  const now = new Date().toISOString();
  const stamp = { created_at: now, updated_at: now };
  const uid = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
  const brands = [{ id: uid(1), name: "SKF", is_active: true, ...stamp }];
  const suppliers = [
    {
      id: uid(2),
      name: "Precision Supply Co.",
      notes: "Lahore supplier",
      is_active: true,
      emails: [
        {
          id: uid(20),
          email: "sales@supplier.test",
          kind: "to",
          is_active: true,
        },
      ],
      ...stamp,
    },
  ];
  const bearings = [
    {
      id: uid(3),
      number: "6205",
      number_normalized: "6205",
      description: "Deep groove ball bearing",
      is_active: true,
      ...stamp,
    },
  ];
  const options = [
    {
      id: uid(4),
      bearing_id: uid(3),
      bearing_number: "6205",
      brand: { id: uid(1), name: "SKF" },
      supplier: { id: uid(2), name: suppliers[0].name },
      type: "2RS",
      supplier_part_no: "SKF-6205-2RS",
      city: "Lahore",
      is_active: true,
      stock: 24,
      stock_updated_at: now,
      ...stamp,
    },
  ];
  const customers = ["trial", "trial_expired", "approved"].map(
    (status, index) => ({
      id: uid(10 + index),
      email: `buyer${index}@atlas.test`,
      phone: "+923001234567",
      company_name: [
        "Atlas Industries",
        "Crescent Engineering",
        "Northern Works",
      ][index],
      contact_name: ["Ahmed Khan", "Sara Ali", "Bilal Raza"][index],
      notes: "Industrial customer",
      access_status: status,
      signed_up: true,
      email_verified_at: now,
      trial_ends_at: now,
      approved_at: status === "approved" ? now : null,
      is_active: true,
      has_password: true,
      setup_pending: false,
      deactivated_at: null,
      ...stamp,
    }),
  );
  const phones = [
    {
      id: uid(30),
      phone_e164: "+923001234567",
      is_active: true,
      created_at: now,
    },
  ];
  const quotes = Array.from({ length: 30 }, (_, index) => ({
    id: uid(100 + index),
    reference: `BB-2026-${String(index + 1).padStart(4, "0")}`,
    status: index < 25 ? "requested" : "quoted",
    customer_id: customers[0].id,
    customer_company:
      index === 29
        ? '=HYPERLINK("https://bad.test")'
        : customers[0].company_name,
    customer_email: customers[0].email,
    option_id: options[0].id,
    supplier_id: suppliers[0].id,
    bearing_number: "6205",
    brand: "SKF",
    supplier: suppliers[0].name,
    type: "2RS",
    quantity: 12 + index,
    is_backorder: index % 2 === 1,
    reply_via: index % 2 === 1 ? "whatsapp" : "email",
    reply_to: index % 2 === 1 ? "+923001234567" : customers[0].email,
    customer_note: "Please send your best offer.",
    channel: "app",
    quoted_at: null,
    closed_at: null,
    ...stamp,
  }));
  const histories = new Map();
  const imports = [];
  const sessions = new Map();
  const refreshes = new Map();
  const state = {
    customers,
    brands,
    suppliers,
    bearings,
    options,
    quotes,
    imports,
    refreshCount: 0,
    resetRequests: [],
    passwordResets: [],
    passwordChanges: [],
    replayCount: 0,
    version: "0.1.0",
    mutations: [],
  };
  function tokens(role, initial = false) {
    const access_token = randomUUID();
    const refresh_token = randomUUID();
    sessions.set(access_token, role);
    refreshes.set(refresh_token, role);
    return {
      access_token,
      refresh_token,
      token_type: "bearer",
      access_expires_at: new Date(
        Date.now() + (initial ? 1000 : 900000),
      ).toISOString(),
      refresh_expires_at: new Date(Date.now() + 43200000).toISOString(),
    };
  }
  const detail = (quote) => ({
    quote,
    history: histories.get(quote.id) ?? [
      {
        from_status: null,
        to_status: "requested",
        changed_by_admin_id: null,
        note: null,
        created_at: now,
      },
    ],
    emails: [
      {
        id: uid(40),
        kind: "quote_requested",
        status: "failed",
        to: ["business@bearing.test"],
        cc: [],
        subject: `New request ${quote.reference}`,
        attempts: 1,
        last_error: "Email provider has not been configured.",
        next_attempt_at: now,
        sent_at: null,
        created_at: now,
      },
    ],
  });
  const server = createServer(async (req, res) => {
    const url = new URL(req.url, `http://127.0.0.1:${port}`);
    const path = url.pathname.replace("/api/v1/admin/", "");
    const method = req.method;
    const reply = (body, status = 200) => {
      res.writeHead(status, { "Content-Type": "application/json" });
      res.end(status === 204 ? undefined : JSON.stringify(body));
    };
    // A little latency, like a real network, so cached pages are distinguishable.
    if (state.delayMs) await new Promise((r) => setTimeout(r, state.delayMs));
    let raw = "";
    for await (const chunk of req) raw += chunk.toString();
    let body = {};
    try {
      if (raw && req.headers["content-type"]?.includes("application/json"))
        body = JSON.parse(raw);
    } catch {
      return reply({ message: "Invalid JSON" }, 422);
    }
    if (path === "auth/login") {
      if (
        body.password !== "portal-test-password" ||
        !["admin@bearing.test", "staff@bearing.test"].includes(body.email)
      )
        return reply(
          {
            code: "invalid_credentials",
            message: "Check your email and password.",
          },
          401,
        );
      return reply(
        tokens(body.email.startsWith("staff") ? "staff" : "admin", true),
      );
    }
    if (path === "auth/forgot-password") {
      state.resetRequests.push(body.email);
      return reply(
        {
          message:
            "If this email belongs to an admin account, a reset link has been sent to it.",
        },
        202,
      );
    }
    if (path === "auth/reset-password") {
      if (body.token !== RESET_TOKEN)
        return reply(
          {
            code: "invalid_reset_link",
            message:
              "This reset link is invalid or has expired. Please request a new one.",
          },
          422,
        );
      state.passwordResets.push(body.new_password);
      return reply(null, 204);
    }
    if (path === "auth/refresh") {
      state.refreshCount++;
      const role = refreshes.get(body.refresh_token);
      if (!role) {
        state.replayCount++;
        return reply(
          { code: "invalid_session", message: "Refresh token was reused." },
          401,
        );
      }
      refreshes.delete(body.refresh_token);
      return reply(tokens(role));
    }
    const role = sessions.get(
      req.headers.authorization?.replace("Bearer ", ""),
    );
    if (!role)
      return reply(
        { code: "invalid_session", message: "Sign in required." },
        401,
      );
    if (path === "me")
      return reply({
        id: uid(50),
        email: `${role}@bearing.test`,
        full_name: role === "admin" ? "Rooha Ahmed" : "Support Staff",
        role,
      });
    if (path === "auth/logout") {
      sessions.delete(req.headers.authorization?.replace("Bearer ", ""));
      return reply(null, 204);
    }
    if (path === "auth/change-password") {
      if (body.current_password !== "portal-test-password")
        return reply(
          {
            code: "wrong_password",
            message: "Your current password is incorrect.",
          },
          422,
        );
      state.passwordChanges.push({ role, password: body.new_password });
      return reply(null, 204);
    }
    if (
      role === "staff" &&
      ((method !== "GET" && !path.startsWith("quotes/")) ||
        path.startsWith("imports"))
    )
      return reply(
        { code: "forbidden", message: "Administrator access is required." },
        403,
      );
    if (method !== "GET") state.mutations.push({ path, method, body });
    if (path === "overview") {
      const status = (s) => customers.filter((c) => c.access_status === s);
      state.overviewCalls = (state.overviewCalls ?? 0) + 1;
      return reply({
        new_requests: quotes.filter((q) => q.status === "requested").length,
        trial: status("trial").length,
        trial_expired: status("trial_expired").length,
        approved_customers: status("approved").length,
        active_bearings: bearings.filter((b) => b.is_active).length,
        recent_quotes: quotes.slice(0, 6),
        awaiting_approval: [...status("trial_expired"), ...status("trial")].slice(0, 5),
      });
    }
    if (path === "app-config") {
      if (method === "PUT") state.version = body.min_mobile_version;
      return reply({ min_mobile_version: state.version });
    }
    const [resource, id, action, child, operation] = path.split("/");
    if (resource === "customers" && id && action) {
      const row = customers.find((item) => item.id === id);
      if (action === "phones") {
        if (method === "GET") return reply(phones);
        if (operation === "deactivate") {
          const phone = phones.find((item) => item.id === child);
          phone.is_active = false;
          return reply(phone);
        }
        const phone = {
          id: randomUUID(),
          phone_e164: body.phone,
          is_active: true,
          created_at: now,
        };
        phones.push(phone);
        return reply(phone, 201);
      }
      if (action === "approve") {
        row.approved_at = now;
        row.access_status = "approved";
      }
      if (action === "deactivate") {
        row.is_active = false;
        row.access_status = "deactivated";
      }
      if (action === "activate") {
        row.is_active = true;
        row.access_status = row.approved_at ? "approved" : "trial";
      }
      if (action === "revoke-sessions") return reply(null, 204);
      if (action === "reset-credential") {
        row.has_password = false;
        row.setup_pending = true;
        return reply({
          setup_code: "TEST-SETUP-1234",
          expires_at: new Date(Date.now() + 86400000).toISOString(),
        });
      }
      return reply(row);
    }
    if (resource === "suppliers" && action === "emails") {
      const row = suppliers.find((item) => item.id === id);
      if (child) {
        const email = row.emails.find((item) => item.id === child);
        Object.assign(email, body);
        return reply(email);
      }
      const email = { id: randomUUID(), is_active: true, ...body };
      row.emails.push(email);
      return reply(email, 201);
    }
    if (resource === "options" && action === "stock") {
      const row = options.find((item) => item.id === id);
      if (body.stock !== undefined && body.stock !== null)
        row.stock = body.stock;
      if ("price" in body) row.price = body.price;
      return reply(row);
    }
    if (resource === "catalog-entries" && method === "POST") {
      // Mirrors the backend: "6014-2Z NKE" + brand NKE is bearing 6014-2Z; new brands created.
      const words = body.bearing_number.trim().split(/\s+/);
      const number =
        words.length > 1 &&
        words.at(-1).toLowerCase() === body.brand.trim().toLowerCase()
          ? words.slice(0, -1).join(" ")
          : body.bearing_number.trim();
      let brand = brands.find(
        (b) => b.name.toLowerCase() === body.brand.trim().toLowerCase(),
      );
      if (!brand) {
        brand = {
          id: randomUUID(),
          name: body.brand.trim(),
          is_active: true,
          ...stamp,
        };
        brands.push(brand);
      }
      const existing = options.find(
        (o) =>
          o.bearing_number === number &&
          o.brand.id === brand.id &&
          (o.supplier?.id ?? null) === (body.supplier_id ?? null) &&
          (o.type ?? null) === (body.type ?? null),
      );
      if (existing) {
        if (body.stock !== null) existing.stock = body.stock;
        if (body.price !== null) existing.price = body.price;
        return reply({ option: existing, created: false });
      }
      const option = {
        id: randomUUID(),
        bearing_id: randomUUID(),
        bearing_number: number,
        brand: { id: brand.id, name: brand.name },
        supplier: body.supplier_id
          ? {
              id: body.supplier_id,
              name: suppliers.find((s) => s.id === body.supplier_id)?.name,
            }
          : null,
        type: body.type,
        supplier_part_no: null,
        city: body.city,
        is_active: true,
        stock: body.stock ?? 0,
        price: body.price,
        stock_updated_at: now,
        ...stamp,
      };
      options.unshift(option);
      return reply({ option, created: true }, 201);
    }
    if (resource === "quotes" && id) {
      const row = quotes.find((item) => item.id === id);
      if (action === "status") {
        const valid = {
          requested: ["quoted", "cancelled"],
          quoted: ["closed", "cancelled"],
          closed: [],
          cancelled: [],
        };
        if (!valid[row.status].includes(body.status))
          return reply(
            {
              code: "invalid_status_transition",
              message: "This status change is not allowed.",
            },
            409,
          );
        histories.set(id, [
          ...detail(row).history,
          {
            from_status: row.status,
            to_status: body.status,
            note: body.note,
            changed_by_admin_id: uid(50),
            created_at: now,
          },
        ]);
        row.status = body.status;
      }
      return reply(action === "emails" ? detail(row).emails : detail(row));
    }
    if (resource === "imports" && method === "POST" && !id) {
      const invalid = raw.includes("invalid.csv");
      const record = {
        id: randomUUID(),
        filename: invalid
          ? "invalid.csv"
          : raw.includes("conflict.csv")
            ? "conflict.csv"
            : "catalogue.csv",
        status: "previewed",
        rows_total: 1,
        rows_ok: invalid ? 0 : 1,
        rows_error: invalid ? 1 : 0,
        summary: {
          bearings_created: 0,
          bearings_updated: 0,
          options_created: 0,
          options_updated: 1,
          stock_updated: 1,
          unchanged: 0,
        },
        created_at: now,
        applied_at: null,
        reverted_at: null,
        errors: invalid
          ? [{ line: 2, column: "brand", message: "Brand does not exist." }]
          : [],
      };
      imports.unshift(record);
      return reply(record, 201);
    }
    if (resource === "imports" && id) {
      const row = imports.find((item) => item.id === id);
      if (action === "apply") {
        if (row.filename === "conflict.csv") {
          row.status = "failed";
          row.rows_error = 1;
          row.errors = [
            {
              line: 2,
              column: "brand",
              message: "Brand was deactivated after preview.",
            },
          ];
        } else {
          row.status = "applied";
          row.applied_at = now;
        }
      }
      if (action === "revert") {
        row.status = "reverted";
        row.reverted_at = now;
      }
      return reply(row);
    }
    const collections = {
      customers,
      brands,
      suppliers,
      bearings,
      options,
      quotes,
      imports,
    };
    const collection = collections[resource];
    if (!collection) return reply({ message: "Not found" }, 404);
    if (id) {
      const row = collection.find((item) => item.id === id);
      if (!row) return reply({ message: "Not found" }, 404);
      if (method === "PATCH") Object.assign(row, body);
      return reply(
        resource === "bearings"
          ? {
              ...row,
              options: options.filter((item) => item.bearing_id === id),
            }
          : row,
      );
    }
    if (method === "POST") {
      const row = { id: randomUUID(), ...body, is_active: true, ...stamp };
      if (resource === "customers") {
        Object.assign(row, {
          access_status: "approved",
          approved_at: now,
          signed_up: false,
          has_password: false,
          setup_pending: true,
          trial_ends_at: null,
        });
        customers.unshift(row);
        return reply(
          {
            customer: row,
            setup: { setup_code: "TEST-NEW-1234", expires_at: now },
          },
          201,
        );
      }
      if (resource === "options")
        Object.assign(row, {
          brand: {
            id: body.brand_id,
            name: brands.find((b) => b.id === body.brand_id)?.name,
          },
          supplier: {
            id: body.supplier_id,
            name: suppliers.find((s) => s.id === body.supplier_id)?.name,
          },
          bearing_number: bearings.find((b) => b.id === body.bearing_id)
            ?.number,
        });
      collection.unshift(row);
      return reply(row, 201);
    }
    let rows = [...collection];
    for (const [key, value] of url.searchParams) {
      if (["limit", "offset", "created_from", "created_to"].includes(key))
        continue;
      if (key === "q")
        rows = rows.filter((item) =>
          JSON.stringify(item).toLowerCase().includes(value.toLowerCase()),
        );
      else if (key === "status")
        rows = rows.filter(
          (item) =>
            (resource === "customers" ? item.access_status : item.status) ===
            value,
        );
      else if (key === "brand_id")
        rows = rows.filter((item) => item.brand?.id === value);
      else if (key === "supplier_id")
        rows = rows.filter(
          (item) => (item.supplier?.id ?? item.supplier_id) === value,
        );
      else rows = rows.filter((item) => String(item[key]) === value);
    }
    const offset = Number(url.searchParams.get("offset") ?? 0);
    const limit = Number(url.searchParams.get("limit") ?? 50);
    return reply({
      items: rows.slice(offset, offset + limit),
      total: rows.length,
    });
  });
  await new Promise((resolve) => server.listen(port, "127.0.0.1", resolve));
  return { server, state };
}
