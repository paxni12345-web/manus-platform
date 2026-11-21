import { useState, type ComponentType, type FormEvent } from "react";
import { z } from "zod";
import {
  Form,
  FormControl,
  FormError,
  FormField,
  FormHint,
  FormLabel,
  validateWithZod,
  type FormProps,
} from "./Form";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: T) => React.ReactNode;
}

const meta: Meta<FormProps> = {
  title: "Components/Form",
  component: Form,
};

export default meta;

const schema = z.object({
  email: z.string().email("Please enter a valid email address"),
});

export const Default: StoryObj<FormProps> = {
  render: () => {
    const [email, setEmail] = useState("");
    const [error, setError] = useState<string | undefined>();

    const handleSubmit = (e: FormEvent) => {
      e.preventDefault();
      const res = validateWithZod(schema, { email });
      setError(res.errors.email);
    };

    return (
      <Form onSubmit={handleSubmit} className="max-w-sm">
        <FormField error={error} required>
          <FormLabel>Work email</FormLabel>
          <FormControl>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alex@example.com"
              className="w-full rounded-md border border-border bg-bg px-3 py-2 text-sm text-text"
            />
          </FormControl>
          <FormHint>We will only use this for workspace notifications.</FormHint>
          <FormError />
        </FormField>
        <button
          type="submit"
          className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground"
        >
          Submit
        </button>
      </Form>
    );
  },
};

export const WithError: StoryObj<FormProps> = {
  render: () => (
    <Form className="max-w-sm">
      <FormField error="API key must be at least 16 characters" required>
        <FormLabel>API key</FormLabel>
        <FormControl>
          <input
            type="text"
            defaultValue="short"
            className="w-full rounded-md border border-danger bg-bg px-3 py-2 text-sm text-text"
          />
        </FormControl>
        <FormHint>Found in your developer settings.</FormHint>
        <FormError />
      </FormField>
    </Form>
  ),
};

export const DarkMode: StoryObj<FormProps> = {
  render: () => (
    <div className="dark max-w-sm rounded-xl bg-bg p-6">
      <Form>
        <FormField error="Required field" required>
          <FormLabel>Workspace name</FormLabel>
          <FormControl>
            <input
              type="text"
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text"
            />
          </FormControl>
          <FormHint>Visible to all team members.</FormHint>
          <FormError />
        </FormField>
      </Form>
    </div>
  ),
};

export const ThaiLongText: StoryObj<FormProps> = {
  render: () => (
    <Form className="max-w-sm">
      <FormField error="กรุณาระบุชื่อโครงการที่มีความยาวอย่างน้อย 6 ตัวอักษร" required>
        <FormLabel>ชื่อโครงการสำหรับพื้นที่ทำงานขององค์กร</FormLabel>
        <FormControl>
          <input
            type="text"
            className="w-full rounded-md border border-border bg-bg px-3 py-2 text-sm text-text"
          />
        </FormControl>
        <FormHint>ชื่อนี้จะแสดงในรายงานและประวัติการทำงานทั้งหมดของทีม</FormHint>
        <FormError />
      </FormField>
    </Form>
  ),
};
