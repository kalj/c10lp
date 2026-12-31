// SPDX-License-Identifier: ISC
// nextpnr Himbaechel micro-architecture for the Intel Cyclone 10 LP 10CL016 (c10lp project).  The chip database comes
// from c10lp's validated models (c10lp/nextpnr/c10lp_arch_gen.py); this file packs and checks placement.  Based on the
// nextpnr example uarch (Copyright (C) 2023 gatecat, ISC licence).

#include <algorithm>
#include <cstdlib>

#include "himbaechel_api.h"
#include "log.h"
#include "nextpnr.h"
#include "util.h"

#include "himbaechel_helpers.h"

#define GEN_INIT_CONSTIDS
#define HIMBAECHEL_CONSTIDS "uarch/c10lp/constids.inc"
#define HIMBAECHEL_UARCH c10lp
#include "himbaechel_constids.h"

NEXTPNR_NAMESPACE_BEGIN

namespace {
struct C10lpImpl : HimbaechelAPI
{
    ~C10lpImpl() {};

    po::options_description getUArchOptions() override
    {
        po::options_description specific("Cyclone 10 LP (c10lp) options");
        return specific;
    }

    void init_database(Arch *arch) override
    {
        init_uarch_constids(arch);
        arch->load_chipdb("c10lp/chipdb-10CL016.bin");
        arch->set_speed_grade("DEFAULT");
    }

    void init(Context *ctx) override
    {
        h.init(ctx);
        HimbaechelAPI::init(ctx);
        if (const char *e = getenv("C10LP_LAB_INPUTS"))
            lab_inputs = atoi(e);
        id_en = ctx->id("EN");
        id_clrn = ctx->id("CLRN");
        id_sclr = ctx->id("SCLR");
    }

    void pack() override
    {
        // The clock comes from a GCLK_DRV cell; I/O cells (c10lp_netlist.py --io) are pinned to their pads.  A
        // register's D is its own LUT's output (the only D path).
        // F1 (#98): a carry chain (LUT4 cells linked COUT -> CIN, a start without CIN) is one cluster, rooted at its
        // start: the k-th LUT at z + 2k of the same LAB, each LUT's register (its F's only user, on D) at z + 2k + 1.
        // Built before the LUT-register pairs, which skip cells already in a cluster. A chain that doesn't fit the
        // allowed LEs of one LAB (strict mode leaves LE13 / LE15 out) finds no placement: the design is refused.
        int chains = 0;
        for (auto &cell : ctx->cells) {
            CellInfo *ci = cell.second.get();
            if (ci->type != id_LUT4 || !ci->ports.count(id_COUT) || ci->getPort(id_CIN))
                continue;
            if (!ci->getPort(id_COUT))
                continue; // an arithmetic LE without a carry-out to follow: not a chain of two or more
            // the chain's length first: one longer than a LAB starts at LE0 and continues at LE0 of the LAB below
            // (LE15 -> LE0, dy = -1), so its members get absolute slots, k LEs on: LE k % 16, k / 16 LABs down
            int len = 0;
            for (CellInfo *c = ci; c; len++) {
                NetInfo *co = c->getPort(id_COUT);
                CellInfo *nx = nullptr;
                if (co)
                    for (auto &u : co->users)
                        if (u.cell->type == id_LUT4 && u.port == id_CIN)
                            nx = u.cell;
                c = nx;
            }
            bool wrap = len > 16;
            ci->cluster = ci->name;
            ci->constr_abs_z = wrap;
            ci->constr_z = 0;
            CellInfo *cur = ci;
            for (int k = 0;; k++) {
                if (k > 0) {
                    cur->cluster = ci->name;
                    cur->constr_x = 0;
                    cur->constr_y = wrap ? -(k / 16) : 0;
                    cur->constr_z = wrap ? 2 * (k % 16) : 2 * k;
                    cur->constr_abs_z = wrap;
                    ci->constr_children.push_back(cur);
                }
                NetInfo *f = cur->getPort(id_F);
                if (f && f->users.entries() == 1) {
                    CellInfo *ff = (*f->users.begin()).cell;
                    if (ff->type == id_DFF && (*f->users.begin()).port == id_D && ff->cluster == ClusterId()) {
                        ff->cluster = ci->name;
                        ff->constr_x = 0;
                        ff->constr_y = wrap ? -(k / 16) : 0;
                        ff->constr_z = wrap ? 2 * (k % 16) + 1 : 2 * k + 1;
                        ff->constr_abs_z = wrap;
                        ci->constr_children.push_back(ff);
                    }
                }
                NetInfo *co = cur->getPort(id_COUT);
                CellInfo *nx = nullptr;
                if (co)
                    for (auto &u : co->users)
                        if (u.cell->type == id_LUT4 && u.port == id_CIN)
                            nx = u.cell;
                if (!nx)
                    break;
                if (nx->cluster != ClusterId())
                    log_error("carry chain: %s is in two chains\n", nx->name.c_str(ctx));
                cur = nx;
            }
            chains++;
        }
        if (chains)
            log_info("Constrained %d carry chains.\n", chains);
        int lutffs = h.constrain_cell_pairs(pool<CellTypePort>{{id_LUT4, id_F}}, pool<CellTypePort>{{id_DFF, id_D}}, 1);
        log_info("Constrained %d LUT-register pairs.\n", lutffs);
    }

    // #115: the signals a LAB takes in from outside arrive on its 38 local lines, each reached by few wires; a LAB that needs too many
    // places well and can't be routed.  The limit applies once a LAB holds a LUT outside a carry chain: a chain can't be split.
    int lab_inputs = 0; // 0: no limit
    bool lab_inputs_fit(BelId bel) const
    {
        Loc l = ctx->getBelLocation(bel);
        const NetInfo *seen[64];
        int n = 0;
        bool plain = false;
        for (int z = 0; z < 32; z += 2) {
            BelId b = ctx->getBelByLocation(Loc(l.x, l.y, z));
            const CellInfo *c = b == BelId() ? nullptr : ctx->getBoundBelCell(b);
            if (!c || c->type != id_LUT4)
                continue;
            plain |= !c->ports.count(id_CIN) && !c->ports.count(id_COUT);
            for (auto &p : c->ports) {
                const NetInfo *net = p.second.net;
                if (p.second.type != PORT_IN || !net || p.first == id_CIN || !net->driver.cell)
                    continue;
                BelId d = net->driver.cell->bel;
                if (d != BelId()) {
                    Loc dl = ctx->getBelLocation(d);
                    if (dl.x == l.x && dl.y == l.y)
                        continue;
                }
                if (std::find(seen, seen + n, net) == seen + n)
                    seen[n++] = net;
            }
        }
        return !plain || n <= lab_inputs;
    }

    bool isBelLocationValid(BelId bel, bool explain_invalid) const override
    {
        if (lab_inputs && (ctx->getBelType(bel) == id_LUT4 || ctx->getBelType(bel) == id_DFF) && !lab_inputs_fit(bel))
            return false;
        // a register shares its LE with the LUT that drives it, and no LUT drives a register in another LE
        if (ctx->getBelType(bel) != id_DFF)
            return true;
        const CellInfo *ff = ctx->getBoundBelCell(bel);
        if (!ff)
            return true;
        Loc l = ctx->getBelLocation(bel);
        const CellInfo *lut = ctx->getBoundBelCell(ctx->getBelByLocation(Loc(l.x, l.y, l.z - 1)));
        // the LUT may not be placed yet (constrained placement binds the pair one cell at a time): then only its D
        // check waits; the LAB-wide control checks below run anyway (issue #19)
        if (lut) {
            const NetInfo *d = ff->getPort(id_D);
            if (!d || lut->getPort(id_F) != d)
                return false;
        }
        // LAB-wide controls (LAB_CONTROL_MUX): every register of a LAB shares the clock enable (pair 0, slot 2; a
        // register without one would be gated too) and the sync clear (slot 2 as well, so not both in one LAB), and at
        // most one async clear net drives the LAB (slot 0; per-register enables let others run without it)
        const NetInfo *en = ff->getPort(id_en), *sclr = ff->getPort(id_sclr), *clrn = ff->getPort(id_clrn);
        for (int z = 1; z < 32; z += 2) {
            if (z == l.z)
                continue;
            const CellInfo *o = ctx->getBoundBelCell(ctx->getBelByLocation(Loc(l.x, l.y, z)));
            if (!o || o->type != id_DFF)
                continue;
            if (o->getPort(id_en) != en || o->getPort(id_sclr) != sclr)
                return false;
            const NetInfo *oc = o->getPort(id_clrn);
            if (oc && clrn && oc != clrn)
                return false;
        }
        return !(en && sclr);
    }

    // F1 (#98): in an arithmetic LE (a LUT4 cell with CIN or COUT) the LUT's c position (physical input 0) is the
    // carry-in and DATAD (input 1) is d, unconnected so it reads 1 (the sum half): Quartus moved every a / b we put on
    // DATAD to DATAA / DATAB and kept every one on DATAA / DATAB (cnt12c, 8/8 and 4/4), so a / b take inputs 2 / 3; and only an arithmetic LE may take its own
    // local line (its register into a / b, as Quartus routes counters; the carry chipdb adds LL<n> -> LE<n>_IN<i>,
    // i > 0). Before routing, block for every LE: arithmetic -> IN0 -> L<j>; otherwise its own LL<n> -> IN<i>.
    pool<PipId> blocked;
    void preRoute() override
    {
        blocked.clear();
        int n_ar = 0, n_pl = 0;
        for (auto bel : ctx->getBels()) {
            if (ctx->getBelType(bel) != id_LUT4)
                continue;
            CellInfo *ci = ctx->getBoundBelCell(bel);
            bool arith = ci && (ci->ports.count(id_CIN) || ci->ports.count(id_COUT));
            std::string le = ctx->getBelName(bel)[1].str(ctx);        // "LE<n>_LUT"
            std::string own = "LL" + le.substr(2, le.size() - 6);
            for (int j = 0; j < 4; j++) {
                WireId w = ctx->getBelPinWire(bel, ctx->id(stringf("I[%d]", j)));
                if (w == WireId())
                    continue;
                for (PipId p : ctx->getPipsUphill(w)) {
                    std::string src = ctx->getWireName(ctx->getPipSrcWire(p))[1].str(ctx);
                    if (arith && src.size() >= 4 && (src.compare(src.size() - 4, 4, "_IN0") == 0 ||
                                                     src.compare(src.size() - 4, 4, "_IN1") == 0)) {
                        blocked.insert(p);
                        n_ar++;
                    }
                }
            }
            if (arith)
                continue;
            for (int i = 1; i < 4; i++) {
                WireId w = ctx->getWireByName(IdStringList::concat(ctx->getBelName(bel)[0],
                                                                   ctx->id(le.substr(0, le.size() - 4) + stringf("_IN%d", i))));
                if (w == WireId())
                    continue;
                for (PipId p : ctx->getPipsUphill(w))
                    if (ctx->getWireName(ctx->getPipSrcWire(p))[1].str(ctx) == own) {
                        blocked.insert(p);
                        n_pl++;
                    }
            }
        }
        log_info("Carry: %d carry-position pips blocked in arithmetic LEs, %d own-line pips in plain LEs.\n", n_ar, n_pl);
    }
    bool checkPipAvail(PipId pip) const override { return !blocked.count(pip); }
    IdString getBelBucketForCellType(IdString cell_type) const override { return cell_type; }
    bool isValidBelForCellType(IdString cell_type, BelId bel) const override
    {
        return ctx->getBelType(bel) == cell_type;
    }

  private:
    HimbaechelHelpers h;
    IdString id_en, id_clrn, id_sclr;
};

struct C10lpArch : HimbaechelArch
{
    C10lpArch() : HimbaechelArch("c10lp") {};
    bool match_device(const std::string &device) override { return device == "10CL016"; }
    std::unique_ptr<HimbaechelAPI> create(const std::string &device) override
    {
        return std::make_unique<C10lpImpl>();
    }
} c10lpArch;
} // namespace

NEXTPNR_NAMESPACE_END
