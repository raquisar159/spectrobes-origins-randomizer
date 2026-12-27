// DecompileAt.java - Ghidra headless script: print the decompiled C of the function
// containing each given address, plus the disassembly around that address.
//
// What it does:
//   For every address argument, finds the function that contains it (creating one
//   in memory if Ghidra's analysis missed it), decompiles it, and writes:
//     - function name, entry point and size
//     - ~10 instructions of disassembly around the address (target marked "=>")
//     - the decompiled C, with lines that come from the target address marked ">>"
//   All output goes to the file named by the first argument (clean text, no log noise).
//
// How to run: normally via decompile.ps1 in this folder. Direct use:
//   analyzeHeadless.bat <projectDir> spectrobes -process main.dol -noanalysis -readOnly
//       -scriptPath <this folder> -postScript DecompileAt.java <outFile> 0x80036140 [0x... ...]
//@category Spectrobes

import java.io.PrintWriter;
import java.util.List;

import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.app.decompiler.ClangLine;
import ghidra.app.decompiler.ClangToken;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileOptions;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.decompiler.component.DecompilerUtils;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.Listing;

public class DecompileAt extends GhidraScript {

    @Override
    protected void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 2) {
            printerr("usage: DecompileAt.java <outFile> <address> [address...]");
            return;
        }
        DecompInterface decomp = new DecompInterface();
        decomp.setOptions(new DecompileOptions());
        decomp.openProgram(currentProgram);

        try (PrintWriter out = new PrintWriter(args[0], "UTF-8")) {
            for (int i = 1; i < args.length; i++) {
                handle(decomp, out, args[i]);
            }
        }
        decomp.dispose();
    }

    private void handle(DecompInterface decomp, PrintWriter out, String text) {
        out.println("==================================================================");
        out.println("Address " + text);
        Address addr = toAddr(text);
        if (addr == null || currentProgram.getMemory().getBlock(addr) == null) {
            out.println("  not a valid address in main.dol (it may be in a REL module or the heap)");
            return;
        }
        Listing listing = currentProgram.getListing();
        Function func = getFunctionContaining(addr);
        if (func == null) {
            // Analysis missed it: try to build a function around this spot, in memory only.
            Address start = findLikelyStart(addr);
            if (start != null && new CreateFunctionCmd(start).applyTo(currentProgram, monitor)) {
                func = getFunctionAt(start);
                out.println("  (no function found by analysis; created one at " + start + ")");
            }
        }
        if (func == null) {
            out.println("  no function contains this address");
            return;
        }
        out.println("Function " + func.getName() + "  entry " + func.getEntryPoint()
                + "  size 0x" + Long.toHexString(func.getBody().getNumAddresses()));

        out.println("\n--- disassembly around " + addr + " ---");
        Instruction ins = listing.getInstructionContaining(addr);
        Instruction cur = ins;
        for (int k = 0; k < 5 && cur != null && cur.getPrevious() != null; k++) {
            cur = cur.getPrevious();
        }
        for (int k = 0; k < 11 && cur != null; k++) {
            String mark = (ins != null && cur.getAddress().equals(ins.getAddress())) ? "=> " : "   ";
            out.println(mark + cur.getAddress() + "  " + cur);
            cur = cur.getNext();
        }

        DecompileResults res = decomp.decompileFunction(func, 120, monitor);
        if (!res.decompileCompleted()) {
            out.println("\n  decompile failed: " + res.getErrorMessage());
            return;
        }
        out.println("\n--- decompiled C (>> = line containing " + addr + ") ---");
        List<ClangLine> lines = DecompilerUtils.toLines(res.getCCodeMarkup());
        for (ClangLine line : lines) {
            boolean hit = false;
            StringBuilder sb = new StringBuilder(" ".repeat(line.getIndent()));
            for (ClangToken tok : line.getAllTokens()) {
                sb.append(tok.getText());
                Address lo = tok.getMinAddress();
                Address hi = tok.getMaxAddress();
                if (lo != null && hi != null && lo.compareTo(addr) <= 0 && hi.compareTo(addr) >= 0) {
                    hit = true;
                }
            }
            out.println((hit ? ">> " : "   ") + sb);
        }
        out.println();
    }

    // Walk back from addr to just after the previous function's end / a blr, as a guess at a start.
    private Address findLikelyStart(Address addr) {
        Instruction cur = currentProgram.getListing().getInstructionContaining(addr);
        if (cur == null) {
            return null;
        }
        for (int k = 0; k < 4096; k++) {
            Instruction prev = cur.getPrevious();
            if (prev == null || getFunctionContaining(prev.getAddress()) != null
                    || prev.getMnemonicString().equals("blr")) {
                return cur.getAddress();
            }
            cur = prev;
        }
        return null;
    }
}
