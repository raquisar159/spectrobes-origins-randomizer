// ApplyLabels.java - Ghidra headless script: put our names from docs/game/game-code.md into the project.
//
// What it does:
//   Reads the tab-separated list that `python tools/research/game_code.py labels FILE` writes
//   (kind, address, name, text per line) and, in main.dol:
//     function  renames the function that starts at the address (makes one if analysis missed it)
//               and puts the text in its plate comment (the box above the function)
//     label     puts the name on the address as its main label, the text as a comment above it
//     comment   puts "name: text" as a comment above the instruction (crashes, hooks, patches)
//   Addresses outside main.dol's memory are skipped and listed. Running it again is safe: names
//   and comments are set again, not doubled.
//
// How to run: normally via apply_labels.ps1 in this folder (it backs the project up first).
// Direct use (no -readOnly, so the changes are saved):
//   analyzeHeadless.bat <projectDir> spectrobes -process main.dol -noanalysis
//       -scriptPath <this folder> -postScript ApplyLabels.java <labels.tsv> <report.txt>
//@category Spectrobes

import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.List;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.SourceType;

public class ApplyLabels extends GhidraScript {

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 2) {
            throw new IllegalArgumentException("usage: ApplyLabels.java <labels.tsv> <report.txt>");
        }
        List<String> lines = Files.readAllLines(Paths.get(args[0]), StandardCharsets.UTF_8);
        int done = 0;
        try (PrintWriter out = new PrintWriter(args[1], "UTF-8")) {
            for (String line : lines) {
                String[] f = line.split("\t", 4);
                if (f.length < 4) {
                    continue;
                }
                String kind = f[0], name = f[2], text = f[3];
                Address addr = toAddr(Long.parseLong(f[1], 16));
                if (!currentProgram.getMemory().contains(addr)) {
                    out.println("skipped (not in main.dol): " + f[1] + " " + name);
                    continue;
                }
                switch (kind) {
                    case "function":
                        applyFunction(out, addr, name, text);
                        break;
                    case "label":
                        createLabel(addr, name, true, SourceType.USER_DEFINED);
                        setPreComment(addr, text);
                        break;
                    case "comment":
                        setPreComment(addr, name + ": " + text);
                        break;
                    default:
                        out.println("unknown kind '" + kind + "': " + line);
                        continue;
                }
                done++;
            }
            out.println("applied " + done + " of " + lines.size());
        }
    }

    private void applyFunction(PrintWriter out, Address addr, String name, String text)
            throws Exception {
        Function fn = getFunctionAt(addr);
        if (fn == null) {
            Function around = getFunctionContaining(addr);
            if (around != null) {
                // Analysis thinks this address is inside another function: label it, don't split.
                out.println("inside " + around.getName() + " (" + around.getEntryPoint()
                        + "), labelled instead: " + addr + " " + name);
                createLabel(addr, name, true, SourceType.USER_DEFINED);
                setPreComment(addr, text);
                return;
            }
            disassemble(addr);
            fn = createFunction(addr, name);
            if (fn == null) {
                out.println("could not make a function, labelled instead: " + addr + " " + name);
                createLabel(addr, name, true, SourceType.USER_DEFINED);
                setPreComment(addr, text);
                return;
            }
            out.println("made function: " + addr + " " + name);
        }
        fn.setName(name, SourceType.USER_DEFINED);
        setPlateComment(addr, name + ": " + text);
    }
}
