using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using BepInEx;
using BepInEx.Configuration;
using UnityEngine;

namespace GK2.ZombieGuild
{
    // Read-only dashboard. No Harmony hooks, no AI calls, no save changes.
    [BepInPlugin("pl.gk2.zombieguild", "Gildia Zombiaków", "0.1.2")]
    public sealed class Plugin : BaseUnityPlugin
    {
        private const string ExpectedSha = "7f8170ceee77ca3750aae1532a989f696742ecccb16491090dffb3f52099dfa4";
        private const BindingFlags Members = BindingFlags.Public | BindingFlags.NonPublic |
            BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly;
        private ConfigEntry<bool> guildEnabled;
        private ConfigEntry<KeyCode> hotkey;
        private bool ready, open, oldInput = true, idleOnly, details;
        private float nextRefresh, windowWidth;
        private Vector2 scroll;
        private WorldData displayWorld;
        private string displayScene, message = "";
        private int unresolved;
        private MethodInfo getZombie;
        private Type systemType, zombieType, guidType;
        private readonly List<Row> rows = new List<Row>();
        private readonly HashSet<string> reported = new HashSet<string>();

        private enum Activity { Idle, Moving, Assigned, Working, Blocked, NotIdle, Unknown }
        private sealed class Row
        {
            public string Id, Name, NameSource, Role, Location, Station, Level, NativeState, Reason;
            public Activity Status;
        }

        private void Awake()
        {
            guildEnabled = Config.Bind("General", "Enabled", true, "Enable the read-only F7 dashboard.");
            hotkey = Config.Bind("General", "OpenKey", KeyCode.F7, "Open/close Zombie Guild.");
            try {
                string dll = Path.Combine(Application.dataPath, "Managed", "Assembly-CSharp.dll");
                using (var sha = SHA256.Create())
                using (var stream = File.OpenRead(dll)) {
                    string actual = BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
                    if (actual != ExpectedSha) throw new InvalidOperationException("Unsupported Assembly-CSharp SHA-256: " + actual);
                }
                Assembly game = typeof(MainGame).Assembly;
                systemType = game.GetType("ZombieSystemData", true);
                zombieType = game.GetType("ZombieWgoData", true);
                guidType = game.GetType("SGuid", true);
                getZombie = systemType.GetMethod("GetZombie", BindingFlags.Public | BindingFlags.NonPublic |
                    BindingFlags.Instance, null, new[] {guidType}, null);
                if (getZombie == null || getZombie.ReturnType != zombieType ||
                    FindMember(systemType, "zombieOnSceneWgoIds") == null ||
                    FindMember(typeof(MainGame), "ZombieSystemData") == null)
                    throw new MissingMemberException("ZombieSystemData registry API");
                ready = true;
                Logger.LogInfo("Gildia Zombiaków 0.1.2 alpha: F7, read-only, registry validated.");
            } catch (Exception ex) {
                ready = false;
                message = "Niezgodna wersja gry lub API rejestru. Sprawdź log.";
                Logger.LogError(ex);
            }
        }

        private static MemberInfo FindMember(Type type, string name)
        {
            for (Type t = type; t != null; t = t.BaseType) {
                var p = t.GetProperty(name, Members);
                if (p != null && p.GetIndexParameters().Length == 0 && p.GetGetMethod(true) != null) return p;
                var f = t.GetField(name, Members);
                if (f != null) return f;
            }
            return null;
        }

        private static object Read(object target, string name)
        {
            if (target == null) return null;
            Type type = target as Type ?? target.GetType();
            object instance = target is Type ? null : target;
            MemberInfo m = FindMember(type, name);
            var p = m as PropertyInfo;
            if (p != null && (instance != null || p.GetGetMethod(true).IsStatic))
                return p.GetValue(p.GetGetMethod(true).IsStatic ? null : instance, null);
            var f = m as FieldInfo;
            if (f != null && (instance != null || f.IsStatic)) return f.GetValue(f.IsStatic ? null : instance);
            return null;
        }

        private void WarnOnce(string key, string value)
        {
            if (reported.Add(key)) Logger.LogWarning(value);
        }

        private object Optional(object target, string name)
        {
            try { return Read(target, name); }
            catch (Exception ex) {
                WarnOnce("read:" + (target == null ? "" : target.GetType().FullName) + ":" + name,
                    "Gildia Zombiaków: optional read " + name + " failed: " + ex.Message);
                return null;
            }
        }

        private static string Text(object o)
        {
            return o == null ? "" : Convert.ToString(o, CultureInfo.InvariantCulture);
        }

        private static bool? Flag(object value)
        {
            return value is bool ? (bool?)value : null;
        }

        private bool TrySession(out WorldData world, out PlayerData player)
        {
            world = null; player = null;
            if (!ready || MainGame.Instance == null || MainGame.Instance.gameState.ToString() != "InGame") return false;
            if (LazyNetwork.IsInitialized) {
                var net = LazyNetwork.NetworkManager;
                if (net == null || net.IsCoopGame) return false;
            }
            var save = MainGame.Instance.GameSave;
            player = MainGame.PlayerData;
            if (save == null || player == null || String.IsNullOrEmpty(player.currentGameSceneId)) return false;
            world = save.WorldData;
            return world != null;
        }

        private static readonly Dictionary<string,string> Names = new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase) {
            {"conveyor","Fabryka"}, {"conveyor_storage","Magazyn przenośników"},
            {"alchemy_lab","Laboratorium alchemiczne"}, {"astrologer_tower","Wieża astrologa"},
            {"basement_writing","Piwnica – pisarstwo"}, {"bathhouse","Łaźnia"},
            {"carrier","Tragarze"}, {"church","Kościół"}, {"garden","Ogród"},
            {"graveyard","Cmentarz"}, {"home","Dom"}, {"mine","Kopalnia"},
            {"morgue","Kostnica"}, {"warehouse","Magazyn"}, {"warehouse_cellar","Piwnica magazynu"},
            {"porter_station_conveyor_storage","Stacja tragarzy fabryki"}
        };

        private static string Friendly(string id)
        {
            if (String.IsNullOrEmpty(id)) return "Nieznane";
            string label;
            if (Names.TryGetValue(id, out label)) return label;
            label = id.Replace('_',' ').Replace('-',' ').Trim();
            return label.Length == 0 ? id : Char.ToUpper(label[0], CultureInfo.CurrentCulture) + label.Substring(1);
        }

        private static string RoleName(string role)
        {
            switch (role) {
                case "Caretaker": return "Dostawca";
                case "Porter": return "Tragarz";
                case "Gardener": return "Ogrodnik";
                case "Fisher": return "Rybak";
                case "Crafter": return "Rzemieślnik";
                default: return Friendly(role);
            }
        }

        private static readonly string[] GivenNameMembers = {
            "ZombieName", "zombieName", "CustomZombieName", "customZombieName",
            "ZombieCustomName", "zombieCustomName", "GivenName", "givenName",
            "CustomName", "customName", "AssignedName", "assignedName",
            "PersonalName", "personalName", "ResurrectionName", "resurrectionName"
        };
        private static readonly string[] ZombieDataMembers = {
            "ZombieData", "zombieData", "ZombieInfo", "zombieInfo", "ZombieItem", "zombieItem",
            "ZombieStats", "zombieStats", "ZombieProperties", "zombieProperties",
            "CorpseData", "corpseData"
        };

        private static bool LooksLikePersonalName(string name, string id, string role, string defId)
        {
            if (String.IsNullOrWhiteSpace(name) || name.Length > 200 ||
                String.Equals(name,id,StringComparison.OrdinalIgnoreCase) ||
                String.Equals(name,role,StringComparison.OrdinalIgnoreCase) ||
                String.Equals(name,defId,StringComparison.OrdinalIgnoreCase)) return false;
            switch (name.ToLowerInvariant()) {
                case "zombie": case "zombiak": case "zombies": case "zombiewgodata": return false;
            }
            foreach (char c in name) if (Char.IsControl(c)) return false;
            return true;
        }

        private string CandidateName(object target, string member, string id, string role, string defId)
        {
            string value = Optional(target,member) as string;
            return LooksLikePersonalName(value,id,role,defId) ? value.Trim() : null;
        }

        private string NameOf(object zombie, string id, string role, out string source)
        {
            string defId = Text(Optional(zombie,"id"));
            foreach (string member in GivenNameMembers) {
                string name = CandidateName(zombie,member,id,role,defId);
                if (name != null) { source = member; return name; }
            }
            foreach (string path in ZombieDataMembers) {
                object data = Optional(zombie,path);
                if (data == null || data is string || System.Object.ReferenceEquals(data,zombie)) continue;
                foreach (string member in GivenNameMembers) {
                    string name = CandidateName(data,member,id,role,defId);
                    if (name != null) { source = path+"."+member; return name; }
                }
                // Bare Name is only a candidate in a dedicated zombie record.
                // Do not display a generic corpse/item/WGO definition name.
                if (data.GetType().Name.IndexOf("Zombie",StringComparison.OrdinalIgnoreCase)>=0) {
                    foreach (string member in new[] {"Name","name"}) {
                        string name = CandidateName(data,member,id,role,defId);
                        if (name != null) { source = path+"."+member; return name; }
                    }
                }
            }
            foreach (string member in new[] {"Name","name"}) {
                MemberInfo m = FindMember(zombie.GetType(),member);
                if (m == null || m.DeclaringType.Name.IndexOf("Zombie",StringComparison.OrdinalIgnoreCase)<0) continue;
                string name = CandidateName(zombie,member,id,role,defId);
                if (name != null) { source = member; return name; }
            }
            source = ""; return null;
        }

        private string LevelOf(object zombie)
        {
            // Explicit level members only. Efficiency, quality and item count
            // are NOT levels and must never be shown as one.
            foreach (string member in new[] {"ZombieLevel", "zombieLevel", "Level", "level"}) {
                object value = Optional(zombie, member);
                if (value == null) continue;
                Type t = value.GetType();
                if (t.IsEnum) return Text(value);
                if (value is byte || value is sbyte || value is short || value is ushort ||
                    value is int || value is uint || value is long || value is ulong) {
                    if (Convert.ToDecimal(value, CultureInfo.InvariantCulture) >= 0) return Text(value);
                }
            }
            return "—";
        }

        private string RoleState(object zombie, string role)
        {
            if (String.IsNullOrEmpty(role)) return "";
            foreach (string member in new[] {role + "State", Char.ToLowerInvariant(role[0]) + role.Substring(1) + "State"}) {
                object v = Optional(zombie, member);
                if (v != null && v.GetType().IsEnum) return Text(v);
            }
            return "";
        }

        private Activity ActivityOf(object zombie, string role, string state, out string reason)
        {
            bool? moving = Flag(Optional(Optional(zombie, "MovementComponent"), "IsMoving"));
            bool? order = role == "Caretaker" ? Flag(Optional(zombie, "HasCaretakerExecutingOrder")) : null;
            bool? idle = Flag(Optional(zombie, "IsIdle"));
            bool? working = Flag(Optional(zombie, "IsWorking"));
            switch (state) {
                case "FailedToFindPath": case "WaitingForItems": case "WaitingForOutput":
                case "Blocked": case "Paused":
                    reason = "Natywny stan wstrzymania"; return Activity.Blocked;
            }
            if (moving == true) { reason = "MovementComponent.IsMoving"; return Activity.Moving; }
            if (working == true) { reason = "IsWorking"; return Activity.Working; }
            if (order == true) { reason = "Ma aktywne zlecenie dostawcy"; return Activity.Assigned; }
            switch (state) {
                case "GoToInventoryToPickUpOrderItem": case "PickingUpOrderItemFromInventory":
                    reason = "Natywny stan realizacji zlecenia"; return Activity.Working;
                case "Idle": case "WaitingForOrder": case "WaitForOrder":
                case "WaitingForTask": case "WaitForTask":
                    reason = "Natywny stan oczekiwania"; return Activity.Idle;
            }
            if (idle == true) { reason = "IsIdle"; return Activity.Idle; }
            if (idle == false) { reason = "IsIdle = false"; return Activity.NotIdle; }
            // Native caretaker order flag plus confirmed lack of movement.
            // Unknown roles or missing movement information are NOT idle.
            if (role == "Caretaker" && order == false && moving == false) {
                reason = "Brak zlecenia i ruchu"; return Activity.Idle;
            }
            reason = "Brak jednoznacznego stanu pracy"; return Activity.Unknown;
        }

        private void Diagnose(object z, string role, Row row)
        {
            string key = "schema:" + role;
            if (!reported.Add(key)) return;
            var names = new List<string>();
            for (Type t = z.GetType(); t != null && t != typeof(object); t = t.BaseType) {
                foreach (MemberInfo m in t.GetMembers(Members)) {
                    if (!(m is FieldInfo) && !(m is PropertyInfo)) continue;
                    string n = m.Name.ToLowerInvariant();
                    if (n.Contains("level") || n.Contains("state") || n.Contains("idle") ||
                        n.Contains("work") || n.Contains("zombie") || n.Contains("quality") ||
                        n.Contains("efficien") || n.Contains("order") || n.Contains("name"))
                        names.Add(t.Name + "." + m.Name);
                }
            }
            foreach (string path in ZombieDataMembers) {
                object data = Optional(z,path);
                if (data == null || data is string || System.Object.ReferenceEquals(data,z)) continue;
                for (Type t = data.GetType(); t != null && t != typeof(object); t = t.BaseType)
                    foreach (MemberInfo m in t.GetMembers(Members))
                        if ((m is FieldInfo || m is PropertyInfo) &&
                            m.Name.IndexOf("name",StringComparison.OrdinalIgnoreCase)>=0)
                            names.Add(path+"."+t.Name+"."+m.Name);
            }
            Logger.LogInfo("ZombieGuild diagnostic role=" + role + "; level=" + row.Level +
                "; state=" + row.NativeState + "; nameSource=" +
                (String.IsNullOrEmpty(row.NameSource) ? "unresolved" : row.NameSource) +
                "; members=" + String.Join(", ", names.ToArray()));
        }

        private Row Describe(object zombie, string id, string playerScene)
        {
            string role = Text(Optional(zombie, "ZombieType"));
            object zone = Optional(zombie, "WorldZoneData");
            object station = Optional(zombie, "AttachedWgoData");
            string world = Text(Optional(zombie, "WorldId"));
            string zoneId = Text(Optional(zone, "id"));
            string stationId = Text(Optional(station, "id"));
            string location = Friendly(zoneId);
            if (!String.IsNullOrEmpty(world))
                location += " / " + world + (world == playerScene ? " [ta mapa]" : "");
            object position = Optional(zombie, "Position");
            if (position is Vector3) {
                Vector3 p = (Vector3)position;
                location += String.Format(CultureInfo.InvariantCulture, "  ({0:0}, {1:0})", p.x, p.z);
            }
            string state = RoleState(zombie, role);
            string reason;
            Activity activity = ActivityOf(zombie, role, state, out reason);
            string nameSource;
            string name = NameOf(zombie,id,role,out nameSource);
            var row = new Row { Id = id, Name = name, NameSource = nameSource, Role = RoleName(role), Location = location,
                Station = String.IsNullOrEmpty(stationId) ? "—" : Friendly(stationId),
                Level = LevelOf(zombie), NativeState = state, Status = activity, Reason = reason };
            Diagnose(zombie, role, row);
            return row;
        }

        private void Refresh(WorldData world, PlayerData player)
        {
            nextRefresh = Time.realtimeSinceStartup + 2f;
            displayWorld = null; rows.Clear(); unresolved = 0;
            object system = Read(typeof(MainGame), "ZombieSystemData");
            if (system == null || !systemType.IsInstanceOfType(system)) throw new InvalidOperationException("Zombie system unavailable.");
            var ids = Read(system, "zombieOnSceneWgoIds") as IEnumerable;
            if (ids == null) throw new InvalidOperationException("Zombie registry unavailable.");
            var seen = new HashSet<string>(StringComparer.Ordinal);
            var result = new List<Row>();
            foreach (object guid in ids) {
                if (guid == null || !guidType.IsInstanceOfType(guid)) { unresolved++; continue; }
                try {
                    string id = Text(Read(guid, "Id"));
                    if (String.IsNullOrEmpty(id)) { unresolved++; continue; }
                    if (!seen.Add(id)) continue;
                    object zombie = getZombie.Invoke(system, new[] {guid});
                    if (zombie == null || !zombieType.IsInstanceOfType(zombie)) { unresolved++; continue; }
                    if (Flag(Optional(zombie, "isTempObject")) == true) continue;
                    result.Add(Describe(zombie, id, player.currentGameSceneId));
                } catch (Exception ex) {
                    unresolved++;
                    WarnOnce("row:" + ex.GetType().Name + ":" + ex.Message, "ZombieGuild row unavailable: " + ex);
                }
            }
            result.Sort(delegate(Row a, Row b) {
                int cmp = (a.Status == Activity.Idle ? 0 : 1).CompareTo(b.Status == Activity.Idle ? 0 : 1);
                if (cmp != 0) return cmp;
                cmp = StringComparer.CurrentCultureIgnoreCase.Compare(a.Location,b.Location);
                if (cmp != 0) return cmp;
                cmp = StringComparer.CurrentCultureIgnoreCase.Compare(a.Name,b.Name);
                return cmp != 0 ? cmp : StringComparer.Ordinal.Compare(a.Id,b.Id);
            });
            rows.AddRange(result);
            displayWorld = world;
            displayScene = player.currentGameSceneId;
            message = "";
        }

        private bool HotkeyPressed()
        {
            if (oldInput) {
                try { if (Input.GetKeyDown(hotkey.Value)) return true; }
                catch { oldInput = false; }
            }
            try {
                Type keyboard = Type.GetType("UnityEngine.InputSystem.Keyboard, Unity.InputSystem");
                if (keyboard == null) return false;
                object current = Optional(keyboard, "current");
                object key = Optional(current, hotkey.Value.ToString().ToLowerInvariant() + "Key");
                return Flag(Optional(key, "wasPressedThisFrame")) == true;
            } catch { return false; }
        }

        private void Update()
        {
            if (!guildEnabled.Value) { open = false; rows.Clear(); displayWorld = null; return; }
            if (HotkeyPressed()) { open = !open; nextRefresh = 0f; scroll = Vector2.zero; }
            if (!open) return;
            try {
                WorldData world; PlayerData player;
                if (!TrySession(out world, out player)) { rows.Clear(); displayWorld = null; return; }
                if (Time.realtimeSinceStartup >= nextRefresh ||
                    (displayWorld != null && (!ReferenceEquals(displayWorld, world) || displayScene != player.currentGameSceneId)))
                    Refresh(world, player);
            } catch (Exception ex) {
                nextRefresh = Time.realtimeSinceStartup + 2f;
                rows.Clear(); displayWorld = null;
                message = "Nie udało się odczytać rejestru. Sprawdź log.";
                WarnOnce("refresh:" + ex.GetType().Name + ":" + ex.Message, "ZombieGuild registry: " + ex);
            }
        }

        private static string StatusName(Activity a)
        {
            switch (a) {
                case Activity.Idle: return "BEZCZYNNY";
                case Activity.Moving: return "W drodze";
                case Activity.Assigned: return "Ma zadanie";
                case Activity.Working: return "Pracuje";
                case Activity.Blocked: return "Wstrzymany";
                case Activity.NotIdle: return "Nie jest bezczynny";
                default: return "Nieustalony";
            }
        }

        private void OnGUI()
        {
            if (!open) return;
            try {
                float w = Math.Min(930f, Screen.width - 24f), h = Math.Min(620f, Screen.height - 24f);
                if (w < 440f || h < 220f) return;
                windowWidth = w;
                GUI.Window(0x474B5A, new Rect((Screen.width-w)/2f,(Screen.height-h)/2f,w,h),
                    DrawWindow, "Gildia Zombiaków | F7 | 0.1.2 alpha");
            } catch (Exception ex) {
                open = false;
                WarnOnce("gui:" + ex.Message, "ZombieGuild GUI: " + ex);
            }
        }

        private void DrawWindow(int id)
        {
            GUILayout.BeginVertical();
            GUILayout.BeginHorizontal();
            idleOnly = GUILayout.Toggle(idleOnly, " Tylko bezczynne");
            details = GUILayout.Toggle(details, " Szczegóły");
            GUILayout.FlexibleSpace();
            if (GUILayout.Button("Odśwież", GUILayout.Width(90))) nextRefresh = 0f;
            if (GUILayout.Button("Zamknij", GUILayout.Width(90))) open = false;
            GUILayout.EndHorizontal();
            if (!ready || displayWorld == null) {
                GUILayout.Label(!ready ? "Mod nieaktywny." : "Wczytaj zapis jednoosobowy / poczekaj na dane.");
                GUILayout.Label(message);
                GUILayout.EndVertical(); return;
            }
            int idle = 0, unknown = 0, blocked = 0, missingLevel = 0, missingName = 0;
            foreach (Row r in rows) {
                if (r.Status == Activity.Idle) idle++;
                if (r.Status == Activity.Unknown) unknown++;
                if (r.Status == Activity.Blocked) blocked++;
                if (r.Level == "—") missingLevel++;
                if (String.IsNullOrEmpty(r.Name)) missingName++;
            }
            GUILayout.Label("W rejestrze na scenach: " + rows.Count + "  |  Bezczynne: " + idle +
                "  |  Wstrzymane: " + blocked + "  |  Stan nieustalony: " + unknown);
            if (missingLevel > 0) GUILayout.Label("Brak odczytu poziomu: " + missingLevel + "  (— = brak danych)");
            if (missingName > 0) GUILayout.Label("Nie odczytano imienia przy wskrzeszeniu: " + missingName);
            if (unresolved > 0) GUILayout.Label("Nieodczytane wpisy rejestru: " + unresolved);
            if (rows.Count == 0) GUILayout.Label("Brak zombiaków w rejestrze na scenach.");
            var wrap = new GUIStyle(GUI.skin.label); wrap.wordWrap = true;
            float roleWidth = windowWidth * .17f, placeWidth = windowWidth * .36f,
                levelWidth = windowWidth * .10f, statusWidth = windowWidth * .22f;
            GUILayout.BeginHorizontal();
            GUILayout.Label("Imię / rola", GUILayout.Width(roleWidth));
            GUILayout.Label("Położenie / przydział", GUILayout.Width(placeWidth));
            GUILayout.Label("Poziom", GUILayout.Width(levelWidth));
            GUILayout.Label("Status", GUILayout.Width(statusWidth));
            GUILayout.EndHorizontal();
            scroll = GUILayout.BeginScrollView(scroll);
            int visible = 0;
            foreach (Row r in rows) {
                if (idleOnly && r.Status != Activity.Idle) continue;
                visible++;
                GUILayout.BeginVertical(GUI.skin.box);
                GUILayout.BeginHorizontal();
                GUILayout.Label((r.Name ?? "Imię nieustalone") + "\n" + r.Role + "\n#" + r.Id.Substring(0, Math.Min(8,r.Id.Length)), wrap, GUILayout.Width(roleWidth));
                GUILayout.Label(r.Location + "\nPrzydział: " + r.Station, wrap, GUILayout.Width(placeWidth));
                GUILayout.Label(r.Level, wrap, GUILayout.Width(levelWidth));
                GUILayout.Label(StatusName(r.Status), wrap, GUILayout.Width(statusWidth));
                GUILayout.EndHorizontal();
                if (details) GUILayout.Label("ID: " + r.Id + " | Stan: " +
                    (String.IsNullOrEmpty(r.NativeState) ? "—" : r.NativeState) + " | " + r.Reason +
                    " | Źródło imienia: " + (String.IsNullOrEmpty(r.NameSource) ? "—" : r.NameSource), wrap);
                GUILayout.EndVertical();
            }
            if (idleOnly && visible == 0) GUILayout.Label("Brak potwierdzonych bezczynnych zombiaków.");
            GUILayout.EndScrollView();
            GUILayout.Label("Odczyt co 2 s tylko w otwartym panelu. Dane nie zmieniają gry.");
            GUILayout.EndVertical();
        }
    }
}
