import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { z } from "zod";
import { expectNoA11yViolations } from "../../test/axe";
import {
  Form,
  FormControl,
  FormError,
  FormField,
  FormHint,
  FormLabel,
  validateWithZod,
} from "./Form";

describe("Form", () => {
  it("links label, hint, and alert error via aria-describedby", () => {
    render(
      <Form>
        <FormField error="Email is invalid" required>
          <FormLabel>Email</FormLabel>
          <FormControl>
            <input type="email" />
          </FormControl>
          <FormHint>Enter your work email</FormHint>
          <FormError />
        </FormField>
      </Form>,
    );

    const input = screen.getByLabelText(/Email/);
    const alert = screen.getByRole("alert");
    const hint = screen.getByText("Enter your work email");

    expect(alert).toHaveTextContent("Email is invalid");
    expect(input).toHaveAttribute("aria-invalid", "true");
    const describedBy = input.getAttribute("aria-describedby") ?? "";
    expect(describedBy).toContain(hint.id);
    expect(describedBy).toContain(alert.id);
  });

  it("validates payloads using validateWithZod", () => {
    const schema = z.object({
      name: z.string().min(3, "Too short"),
    });

    const invalid = validateWithZod(schema, { name: "ab" });
    expect(invalid.success).toBe(false);
    expect(invalid.errors.name).toBe("Too short");

    const valid = validateWithZod(schema, { name: "Alice" });
    expect(valid.success).toBe(true);
    expect(valid.errors).toEqual({});
  });

  it("submits form without native validation blocking custom handler", () => {
    let submitted = false;
    render(
      <Form
        onSubmit={(e) => {
          e.preventDefault();
          submitted = true;
        }}
      >
        <FormField required>
          <FormLabel>Title</FormLabel>
          <FormControl>
            <input type="text" />
          </FormControl>
        </FormField>
        <button type="submit">Save</button>
      </Form>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(submitted).toBe(true);
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <Form>
        <FormField error="Required" required>
          <FormLabel>Username</FormLabel>
          <FormControl>
            <input type="text" />
          </FormControl>
          <FormHint>Pick a unique handle</FormHint>
          <FormError />
        </FormField>
      </Form>,
    );
    await expectNoA11yViolations(container);
  });
});
