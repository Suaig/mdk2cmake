"""
Main window for MDK2CMake GUI application.

Provides a Tkinter-based interface for converting Keil projects to CMake.
"""

import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext, messagebox
from pathlib import Path
from typing import Literal
import threading

from src.models import KeilProject, KeilTarget, SctScript
from src.parsers.uvprojx_parser import UvprojxParser
from src.parsers.sct_parser import SctParser
from src.converters.sct_to_ld import SctToLdConverter
from src.converters.sct_to_ld_ai import SctToLdAiConverter
from src.generators.cmake_generator import CMakeGenerator
from src.utils.logger import logger


class MainWindow:
    """Main application window."""

    def __init__(self) -> None:
        """Initialize the main window."""
        self.root = tk.Tk()
        self.root.title("MDK2CMake Converter")
        self.root.geometry("700x750")
        self.root.minsize(600, 650)

        # Data
        self.project: KeilProject | None = None
        self.sct_files: list[Path] = []

        # Variables
        self.uvprojx_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.startup_path = tk.StringVar()
        self.target_var = tk.StringVar()
        self.sct_var = tk.StringVar()
        self.toolchain_var = tk.StringVar(value="both")
        self.output_mode_var = tk.StringVar(value="inplace")
        self.sct_method_var = tk.StringVar(value="builtin")
        self.api_type_var = tk.StringVar(value="openai")
        self.api_endpoint_var = tk.StringVar(value="https://api.openai.com/v1/chat/completions")
        self.api_key_var = tk.StringVar()
        self.api_model_var = tk.StringVar(value="gpt-4o")

        self._setup_ui()

    def _setup_ui(self) -> None:
        """Setup the user interface."""
        # Main container with padding
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky="nsew")

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)

        row = 0

        # === File Selection ===
        ttk.Label(main_frame, text="Keil Project File (.uvprojx):").grid(
            row=row, column=0, sticky="w", pady=(0, 5)
        )
        row += 1

        file_frame = ttk.Frame(main_frame)
        file_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        file_frame.columnconfigure(0, weight=1)

        ttk.Entry(file_frame, textvariable=self.uvprojx_path).grid(
            row=0, column=0, sticky="ew", padx=(0, 5)
        )
        ttk.Button(file_frame, text="Browse...", command=self._on_browse_uvprojx).grid(
            row=0, column=1
        )
        row += 1

        # Output directory
        ttk.Label(main_frame, text="Output Directory:").grid(
            row=row, column=0, sticky="w", pady=(0, 5)
        )
        row += 1

        output_frame = ttk.Frame(main_frame)
        output_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        output_frame.columnconfigure(0, weight=1)

        ttk.Entry(output_frame, textvariable=self.output_path).grid(
            row=0, column=0, sticky="ew", padx=(0, 5)
        )
        ttk.Button(output_frame, text="Browse...", command=self._on_browse_output).grid(
            row=0, column=1
        )
        row += 1

        # === Project Settings ===
        settings_frame = ttk.LabelFrame(main_frame, text="Project Settings", padding="10")
        settings_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        settings_frame.columnconfigure(1, weight=1)
        row += 1

        # Target selection
        ttk.Label(settings_frame, text="Target:").grid(row=0, column=0, sticky="w", pady=2)
        self.target_combo = ttk.Combobox(
            settings_frame, textvariable=self.target_var, state="readonly"
        )
        self.target_combo.grid(row=0, column=1, sticky="ew", pady=2)

        # SCT file selection
        ttk.Label(settings_frame, text="SCT File:").grid(row=1, column=0, sticky="w", pady=2)
        self.sct_combo = ttk.Combobox(
            settings_frame, textvariable=self.sct_var, state="readonly"
        )
        self.sct_combo.grid(row=1, column=1, sticky="ew", pady=2)

        # Toolchain selection
        ttk.Label(settings_frame, text="Toolchain:").grid(row=2, column=0, sticky="w", pady=2)
        toolchain_frame = ttk.Frame(settings_frame)
        toolchain_frame.grid(row=2, column=1, sticky="w", pady=2)

        ttk.Radiobutton(
            toolchain_frame, text="GCC", variable=self.toolchain_var, value="gcc"
        ).pack(side="left", padx=(0, 10))
        ttk.Radiobutton(
            toolchain_frame, text="ST ARM Clang", variable=self.toolchain_var, value="clang"
        ).pack(side="left", padx=(0, 10))
        ttk.Radiobutton(
            toolchain_frame, text="Both", variable=self.toolchain_var, value="both"
        ).pack(side="left")

        # === Output Options ===
        output_options_frame = ttk.LabelFrame(main_frame, text="Output Options", padding="10")
        output_options_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        output_options_frame.columnconfigure(1, weight=1)
        row += 1

        # Output mode
        ttk.Label(output_options_frame, text="Output Mode:").grid(
            row=0, column=0, sticky="w", pady=2
        )
        mode_frame = ttk.Frame(output_options_frame)
        mode_frame.grid(row=0, column=1, sticky="w", pady=2)

        ttk.Radiobutton(
            mode_frame, text="In-place", variable=self.output_mode_var, value="inplace"
        ).pack(side="left", padx=(0, 10))
        ttk.Radiobutton(
            mode_frame, text="Standalone", variable=self.output_mode_var, value="standalone"
        ).pack(side="left")

        ttk.Label(
            output_options_frame,
            text="In-place: Generate CMake files alongside Keil project\n"
            "Standalone: Copy all sources to new directory",
            foreground="gray",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 5))

        # Startup file
        ttk.Label(output_options_frame, text="Startup File (.s):").grid(
            row=2, column=0, sticky="w", pady=2
        )
        startup_frame = ttk.Frame(output_options_frame)
        startup_frame.grid(row=2, column=1, sticky="ew", pady=2)
        startup_frame.columnconfigure(0, weight=1)

        ttk.Entry(startup_frame, textvariable=self.startup_path).grid(
            row=0, column=0, sticky="ew", padx=(0, 5)
        )
        ttk.Button(startup_frame, text="Browse...", command=self._on_browse_startup).grid(
            row=0, column=1
        )

        ttk.Label(
            output_options_frame,
            text="(User must provide GNU-format startup file)",
            foreground="gray",
        ).grid(row=3, column=0, columnspan=2, sticky="w")

        # === SCT Conversion ===
        sct_frame = ttk.LabelFrame(main_frame, text="SCT Conversion", padding="10")
        sct_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        sct_frame.columnconfigure(1, weight=1)
        row += 1

        # Method selection
        ttk.Label(sct_frame, text="Method:").grid(row=0, column=0, sticky="w", pady=2)
        method_frame = ttk.Frame(sct_frame)
        method_frame.grid(row=0, column=1, sticky="w", pady=2)

        ttk.Radiobutton(
            method_frame,
            text="Built-in Rules",
            variable=self.sct_method_var,
            value="builtin",
            command=self._on_sct_method_changed,
        ).pack(side="left", padx=(0, 10))
        ttk.Radiobutton(
            method_frame,
            text="AI API",
            variable=self.sct_method_var,
            value="ai",
            command=self._on_sct_method_changed,
        ).pack(side="left")

        # AI settings frame
        self.ai_frame = ttk.Frame(sct_frame)
        self.ai_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.ai_frame.columnconfigure(1, weight=1)

        ttk.Label(self.ai_frame, text="API Type:").grid(row=0, column=0, sticky="w", pady=2)
        api_type_combo = ttk.Combobox(
            self.ai_frame,
            textvariable=self.api_type_var,
            values=["openai", "anthropic"],
            state="readonly",
            width=15,
        )
        api_type_combo.grid(row=0, column=1, sticky="w", pady=2)
        api_type_combo.bind("<<ComboboxSelected>>", self._on_api_type_changed)

        ttk.Label(self.ai_frame, text="Endpoint:").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(self.ai_frame, textvariable=self.api_endpoint_var).grid(
            row=1, column=1, sticky="ew", pady=2
        )

        ttk.Label(self.ai_frame, text="API Key:").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(self.ai_frame, textvariable=self.api_key_var, show="*").grid(
            row=2, column=1, sticky="ew", pady=2
        )

        ttk.Label(self.ai_frame, text="Model:").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(self.ai_frame, textvariable=self.api_model_var).grid(
            row=3, column=1, sticky="ew", pady=2
        )

        # Initially hide AI settings
        self._on_sct_method_changed()

        # === Log ===
        log_frame = ttk.LabelFrame(main_frame, text="Log", padding="5")
        log_frame.grid(row=row, column=0, columnspan=3, sticky="nsew", pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        main_frame.rowconfigure(row, weight=1)
        row += 1

        self.log_text = scrolledtext.ScrolledText(log_frame, height=10, state="disabled")
        self.log_text.grid(row=0, column=0, sticky="nsew")

        # === Buttons ===
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=row, column=0, columnspan=3, sticky="e")

        ttk.Button(button_frame, text="Convert", command=self._on_convert).pack(
            side="left", padx=5
        )
        ttk.Button(button_frame, text="Clear Log", command=self._on_clear_log).pack(
            side="left", padx=5
        )
        ttk.Button(button_frame, text="Exit", command=self.root.quit).pack(side="left", padx=5)

    def _on_browse_uvprojx(self) -> None:
        """Handle Browse button for uvprojx file."""
        path = filedialog.askopenfilename(
            title="Select Keil Project File",
            filetypes=[("Keil Project", "*.uvprojx"), ("All Files", "*.*")],
        )
        if path:
            self.uvprojx_path.set(path)
            self._on_uvprojx_selected()

    def _on_browse_output(self) -> None:
        """Handle Browse button for output directory."""
        path = filedialog.askdirectory(title="Select Output Directory")
        if path:
            self.output_path.set(path)

    def _on_browse_startup(self) -> None:
        """Handle Browse button for startup file."""
        path = filedialog.askopenfilename(
            title="Select Startup File",
            filetypes=[("Assembly Files", "*.s"), ("All Files", "*.*")],
        )
        if path:
            self.startup_path.set(path)

    def _on_uvprojx_selected(self) -> None:
        """Handle uvprojx file selection - parse and populate combos."""
        try:
            uvprojx_path = Path(self.uvprojx_path.get())
            parser = UvprojxParser(uvprojx_path)
            self.project = parser.parse()

            # Populate target combo
            target_names = [t.name for t in self.project.targets]
            self.target_combo["values"] = target_names
            if target_names:
                self.target_combo.current(0)

            # Find SCT files
            self.sct_files = parser.find_sct_files()
            sct_names = [f.name for f in self.sct_files]
            self.sct_combo["values"] = sct_names
            if sct_names:
                self.sct_combo.current(0)

            # Set default output directory
            if not self.output_path.get():
                self.output_path.set(str(uvprojx_path.parent.parent))

            self._log(f"Loaded project: {self.project.name}")
            self._log(f"Found {len(self.project.targets)} target(s)")
            self._log(f"Found {len(self.sct_files)} SCT file(s)")

        except Exception as e:
            self._log(f"Error loading project: {e}")
            messagebox.showerror("Error", f"Failed to load project:\n{e}")

    def _on_sct_method_changed(self) -> None:
        """Handle SCT method radio button change."""
        if self.sct_method_var.get() == "ai":
            for child in self.ai_frame.winfo_children():
                child.configure(state="normal")
        else:
            for child in self.ai_frame.winfo_children():
                if isinstance(child, (ttk.Entry, ttk.Combobox)):
                    child.configure(state="disabled")

    def _on_api_type_changed(self, event=None) -> None:
        """Handle API type combo change."""
        api_type = self.api_type_var.get()
        if api_type == "openai":
            self.api_endpoint_var.set("https://api.openai.com/v1/chat/completions")
            self.api_model_var.set("gpt-4o")
        else:
            self.api_endpoint_var.set("https://api.anthropic.com/v1/messages")
            self.api_model_var.set("claude-3-5-sonnet-20241022")

    def _on_convert(self) -> None:
        """Handle Convert button click."""
        # Validate inputs
        if not self.project:
            messagebox.showerror("Error", "Please select a Keil project file first.")
            return

        if not self.output_path.get():
            messagebox.showerror("Error", "Please select an output directory.")
            return

        if not self.startup_path.get():
            messagebox.showerror("Error", "Please select a startup file (.s).")
            return

        startup_file = Path(self.startup_path.get())
        if not startup_file.exists():
            messagebox.showerror("Error", f"Startup file not found:\n{startup_file}")
            return

        # Run conversion in a thread
        thread = threading.Thread(target=self._do_convert)
        thread.start()

    def _do_convert(self) -> None:
        """Perform the actual conversion (runs in background thread)."""
        try:
            self._log("Starting conversion...")

            # Get selected target
            target_name = self.target_var.get()
            target = next(
                (t for t in self.project.targets if t.name == target_name), None
            )
            if not target:
                self._log("Error: Target not found")
                return

            self._log(f"Target: {target.name}")
            self._log(f"Device: {target.device}, CPU: {target.cpu}")

            # Get SCT file
            sct_name = self.sct_var.get()
            sct_path = next((f for f in self.sct_files if f.name == sct_name), None)

            # Convert SCT to LD
            ld_content = None
            if sct_path and sct_path.exists():
                self._log(f"Converting SCT file: {sct_path.name}")

                if self.sct_method_var.get() == "builtin":
                    # Rule-based conversion
                    sct_parser = SctParser(sct_path)
                    sct_script = sct_parser.parse()
                    converter = SctToLdConverter(sct_script, target)
                    ld_content = converter.convert()
                    self._log("SCT converted using built-in rules")
                else:
                    # AI conversion
                    api_type = self.api_type_var.get()
                    api_key = self.api_key_var.get()
                    api_endpoint = self.api_endpoint_var.get()
                    model = self.api_model_var.get()

                    if not api_key:
                        self._log("Error: API key is required for AI conversion")
                        return

                    self._log(f"Using {api_type} API for SCT conversion...")
                    sct_content = sct_path.read_text(encoding="utf-8")

                    with SctToLdAiConverter(
                        api_type=api_type,
                        api_key=api_key,
                        api_endpoint=api_endpoint,
                        model=model,
                    ) as converter:
                        ld_content = converter.convert(sct_content, target)

                    self._log("SCT converted using AI API")
            else:
                self._log("Warning: No SCT file selected, using default linker script")
                # Generate a default linker script
                converter = SctToLdConverter(SctScript(), target)
                ld_content = converter.convert()

            # Generate CMake project
            output_dir = Path(self.output_path.get())
            startup_file = Path(self.startup_path.get())
            standalone = self.output_mode_var.get() == "standalone"
            toolchain = self.toolchain_var.get()

            # In standalone mode, check if output_dir overlaps with source
            if standalone:
                # Get the Keil project's parent directory (where Core/, Drivers/ etc. are)
                keil_project_root = self.project.path.parent.parent.resolve()
                output_resolved = output_dir.resolve()

                # If output is same as or inside the Keil project, create a new directory
                try:
                    output_resolved.relative_to(keil_project_root)
                    # Output is inside Keil project - create new directory
                    new_output = output_dir.parent / f"{output_dir.name}_cmake"
                    self._log(f"Standalone mode: Output overlaps with source")
                    self._log(f"Creating new directory: {new_output}")
                    output_dir = new_output
                except ValueError:
                    # Output is outside Keil project - OK
                    pass

            self._log(f"Output directory: {output_dir}")
            self._log(f"Mode: {'Standalone' if standalone else 'In-place'}")
            self._log(f"Toolchain: {toolchain}")

            generator = CMakeGenerator(
                project=self.project,
                target=target,
                output_dir=output_dir,
                toolchain=toolchain,
                standalone=standalone,
                startup_file=startup_file,
                ld_content=ld_content,
            )
            generator.generate()

            self._log("=" * 50)
            self._log("Conversion completed successfully!")
            self._log(f"Output: {output_dir}")

            # Show success message (capture output_dir in lambda default arg)
            final_output = str(output_dir)
            self.root.after(
                0,
                lambda msg=final_output: messagebox.showinfo(
                    "Success",
                    f"CMake project generated successfully!\n\nOutput: {msg}",
                ),
            )

        except Exception as e:
            self._log(f"Error: {e}")
            logger.exception("Conversion failed")
            self.root.after(
                0, lambda: messagebox.showerror("Error", f"Conversion failed:\n{e}")
            )

    def _on_clear_log(self) -> None:
        """Clear the log text area."""
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state="disabled")

    def _log(self, message: str) -> None:
        """
        Add a message to the log.

        :param message: Message to log.
        """

        def do_log():
            self.log_text.configure(state="normal")
            self.log_text.insert(tk.END, message + "\n")
            self.log_text.see(tk.END)
            self.log_text.configure(state="disabled")

        # Schedule on main thread if called from background thread
        self.root.after(0, do_log)
        logger.info(message)

    def run(self) -> None:
        """Run the main window event loop."""
        self.root.mainloop()
