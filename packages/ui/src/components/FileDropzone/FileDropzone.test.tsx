import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { FileDropzone } from "./FileDropzone";

describe("FileDropzone", () => {
  it("accepts valid files and reports invalid file type on drop", () => {
    const onFilesAccepted = vi.fn();
    const onFilesRejected = vi.fn();

    render(
      <FileDropzone
        accept={["image/png", ".pdf"]}
        maxSizeBytes={1024 * 1024}
        onFilesAccepted={onFilesAccepted}
        onFilesRejected={onFilesRejected}
      />,
    );

    const dropText = screen.getByText(/Drag and drop files here/i);
    const zone = dropText.closest("div") as HTMLElement;

    const validFile = new File(["hello"], "report.pdf", { type: "application/pdf" });
    const badFile = new File(["exec"], "script.exe", { type: "application/x-msdownload" });

    fireEvent.drop(zone, {
      dataTransfer: {
        files: [validFile, badFile],
      },
    });

    expect(onFilesAccepted).toHaveBeenCalledWith([validFile]);
    expect(onFilesRejected).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("alert")).toHaveTextContent("Invalid file type: script.exe");
  });

  it("rejects files exceeding maxSizeBytes", () => {
    const onFilesRejected = vi.fn();
    const { container } = render(
      <FileDropzone maxSizeBytes={10} onFilesRejected={onFilesRejected} />,
    );

    const input = container.querySelector('input[type="file"]') as HTMLInputElement;
    const bigFile = new File(["0123456789abcdef"], "large.txt", { type: "text/plain" });
    fireEvent.change(input, { target: { files: [bigFile] } });

    expect(onFilesRejected).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("alert")).toHaveTextContent(/exceeds/i);
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <FileDropzone accept={[".pdf"]} description="PDF files only" />,
    );
    await expectNoA11yViolations(container);
  });
});
