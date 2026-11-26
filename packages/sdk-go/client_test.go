package agentsdk
import "testing"
func TestClientTest(t *testing.T) { if SdkVersion == "" { t.Fatal("empty version") } }
